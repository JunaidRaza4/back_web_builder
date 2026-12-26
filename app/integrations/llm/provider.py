"""Provider-agnostic hosted LLM adapter with reasoning/coding routing & token/cost tracking."""

import asyncio
from dataclasses import dataclass
import json
import time
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.exceptions import (
    ExternalServiceError,
    IntegrationNotConfiguredError,
    RateLimitError,
    ValidationFailedError,
)
from app.integrations.llm.base import LLMProvider, LLMResult, ModelRoute

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class _UsageBreakdown:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    raw_candidate_tokens: int | None = None
    thinking_tokens: int | None = None


class ConfigurableLLMProvider(LLMProvider):
    """Calls hosted OpenAI-compatible, Anthropic, or Gemini APIs with structured JSON output."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self._external_client = client

    def _estimate_cost(
        self, *, model_name: str, prompt_tokens: int | None, completion_tokens: int | None
    ) -> float | None:
        if prompt_tokens is None or completion_tokens is None:
            return None
        in_rate, out_rate = self.settings.resolve_pricing_for_model(model_name)
        cost = (prompt_tokens / 1000.0) * in_rate + (completion_tokens / 1000.0) * out_rate
        return round(cost, 6)

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        route: ModelRoute = "reasoning",
    ) -> tuple[T, LLMResult]:
        provider = self.settings.llm_provider
        if provider == "mock":
            raise IntegrationNotConfiguredError(
                "LLM provider is set to 'mock'; configure a real LLM_PROVIDER for production."
            )
        model_name = self.settings.resolve_model_for_route(route)
        if not self.settings.llm_api_key or not model_name:
            raise IntegrationNotConfiguredError(f"LLM_API_KEY / model for route '{route}'")

        start = time.perf_counter()
        raw_text, usage = await self._call_provider(
            provider=provider,
            model_name=model_name,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema=response_model.model_json_schema(),
        )
        latency_ms = int((time.perf_counter() - start) * 1000)

        try:
            parsed = response_model.model_validate_json(raw_text)
        except ValidationError as exc:
            raise ValidationFailedError(
                "LLM output failed structured schema validation.",
                code="INVALID_LLM_OUTPUT",
                details=[{"msg": str(exc)}],
            ) from exc

        usage_known = usage.prompt_tokens is not None and usage.completion_tokens is not None
        total_tokens = (
            (usage.prompt_tokens + usage.completion_tokens) if usage_known else None  # type: ignore[operator]
        )
        return parsed, LLMResult(
            provider=provider,
            model=model_name,
            route=route,
            usage_known=usage_known,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            raw_candidate_tokens=usage.raw_candidate_tokens,
            thinking_tokens=usage.thinking_tokens,
            tokens_used=total_tokens,
            latency_ms=latency_ms,
            estimated_cost_usd=self._estimate_cost(
                model_name=model_name,
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
            ),
            raw_text=raw_text,
        )

    async def _call_provider(
        self,
        *,
        provider: str,
        model_name: str,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
    ) -> tuple[str, _UsageBreakdown]:
        timeout = httpx.Timeout(self.settings.llm_timeout_seconds)
        attempts = self.settings.llm_max_retries + 1

        for attempt in range(attempts):
            try:
                if provider == "openai_compatible":
                    return await self._call_openai_compatible(
                        model_name=model_name,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        schema=schema,
                        timeout=timeout,
                    )
                if provider == "anthropic":
                    return await self._call_anthropic(
                        model_name=model_name,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        schema=schema,
                        timeout=timeout,
                    )
                if provider == "gemini":
                    return await self._call_gemini(
                        model_name=model_name,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        schema=schema,
                        timeout=timeout,
                    )
                raise IntegrationNotConfiguredError(f"Unsupported LLM_PROVIDER: {provider}")
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                if attempt < attempts - 1:
                    await asyncio.sleep(0.3 * (2**attempt))
                    continue
                raise ExternalServiceError("LLM Provider", "Request timed out or failed.") from exc

        raise ExternalServiceError("LLM Provider", "Exhausted retries.")

    async def _post_json(
        self, url: str, *, headers: dict[str, str], payload: dict[str, Any], timeout: httpx.Timeout
    ) -> dict[str, Any]:
        if self._external_client is not None:
            resp = await self._external_client.post(url, headers=headers, json=payload, timeout=timeout)
        else:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code == 429:
            raise RateLimitError("LLM Provider rate limit or quota exceeded.")
        if resp.status_code in (401, 403):
            raise ExternalServiceError(
                "LLM Provider", f"Provider authentication/permission failed (HTTP {resp.status_code})."
            )
        if resp.status_code >= 400:
            raise ExternalServiceError("LLM Provider", f"HTTP {resp.status_code}")
        return resp.json()

    async def _call_openai_compatible(
        self,
        *,
        model_name: str,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        timeout: httpx.Timeout,
    ) -> tuple[str, _UsageBreakdown]:
        base = (self.settings.llm_base_url or "https://api.openai.com/v1").rstrip("/")
        data = await self._post_json(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {self.settings.llm_api_key}"},
            payload={
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": f"{user_prompt}\n\nRespond ONLY with JSON matching schema:\n{json.dumps(schema)}",
                    },
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.2,
            },
            timeout=timeout,
        )
        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage")
        if isinstance(usage, dict) and "prompt_tokens" in usage and "completion_tokens" in usage:
            return content, _UsageBreakdown(
                prompt_tokens=int(usage["prompt_tokens"]),
                completion_tokens=int(usage["completion_tokens"]),
            )
        return content, _UsageBreakdown()

    async def _call_anthropic(
        self,
        *,
        model_name: str,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        timeout: httpx.Timeout,
    ) -> tuple[str, _UsageBreakdown]:
        base = (self.settings.llm_base_url or "https://api.anthropic.com/v1").rstrip("/")
        data = await self._post_json(
            f"{base}/messages",
            headers={
                "x-api-key": self.settings.llm_api_key,
                "anthropic-version": "2023-06-01",
            },
            payload={
                "model": model_name,
                "max_tokens": 1024,
                "system": system_prompt,
                "messages": [
                    {
                        "role": "user",
                        "content": f"{user_prompt}\n\nRespond ONLY with valid JSON matching schema:\n{json.dumps(schema)}",
                    }
                ],
            },
            timeout=timeout,
        )
        content = data["content"][0]["text"]
        usage = data.get("usage")
        if isinstance(usage, dict) and "input_tokens" in usage and "output_tokens" in usage:
            return content, _UsageBreakdown(
                prompt_tokens=int(usage["input_tokens"]),
                completion_tokens=int(usage["output_tokens"]),
            )
        return content, _UsageBreakdown()

    async def _call_gemini(
        self,
        *,
        model_name: str,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        timeout: httpx.Timeout,
    ) -> tuple[str, _UsageBreakdown]:
        base = (self.settings.llm_base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        url = f"{base}/models/{model_name}:generateContent?key={self.settings.llm_api_key}"
        gen_config: dict[str, Any] = {
            "responseMimeType": "application/json",
            "temperature": 0.2,
        }
        # Gemini's responseSchema rejects $defs/$ref/additionalProperties; use JSON mode + prompt schema for nested models
        schema_str = json.dumps(schema)
        if "$defs" not in schema and "additionalProperties" not in schema_str:
            gen_config["responseSchema"] = schema
            prompt_text = user_prompt
        else:
            prompt_text = f"{user_prompt}\n\nRespond ONLY with valid JSON matching schema:\n{schema_str}"

        data = await self._post_json(
            url,
            headers={},
            payload={
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": prompt_text}]}],
                "generationConfig": gen_config,
            },
            timeout=timeout,
        )
        content = data["candidates"][0]["content"]["parts"][0]["text"]
        usage = data.get("usageMetadata")
        if isinstance(usage, dict) and "promptTokenCount" in usage and "candidatesTokenCount" in usage:
            prompt_tokens = int(usage["promptTokenCount"])
            raw_candidate_tokens = int(usage["candidatesTokenCount"])
            raw_thoughts = usage.get("thoughtsTokenCount")
            thinking_tokens = int(raw_thoughts) if raw_thoughts is not None else None
            billable_output_tokens = raw_candidate_tokens + (thinking_tokens or 0)
            return content, _UsageBreakdown(
                prompt_tokens=prompt_tokens,
                completion_tokens=billable_output_tokens,
                raw_candidate_tokens=raw_candidate_tokens,
                thinking_tokens=thinking_tokens,
            )
        return content, _UsageBreakdown()
