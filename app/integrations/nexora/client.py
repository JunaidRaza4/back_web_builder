"""Shared async HTTP client for Nexora Core Platform APIs."""

import asyncio
from typing import Any

import httpx

from app.core.config import Settings
from app.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    ExternalServiceError,
    IntegrationNotConfiguredError,
    NotFoundError,
    ValidationFailedError,
)


class NexoraCoreClient:
    """Typed HTTP client with timeouts, correlation IDs, and safe retry rules."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self._external_client = client

    def _ensure_configured(self) -> str:
        base_url = self.settings.nexora_core_base_url.strip().rstrip("/")
        if not base_url:
            raise IntegrationNotConfiguredError("Nexora Core API (NEXORA_CORE_BASE_URL)")
        return base_url

    async def request(
        self,
        method: str,
        path: str,
        *,
        user_token: str | None = None,
        use_service_token: bool = False,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        base_url = self._ensure_configured()
        url = f"{base_url}{path}"

        headers: dict[str, str] = {"Accept": "application/json"}
        if correlation_id:
            headers["X-Correlation-ID"] = correlation_id
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        if user_token:
            headers["Authorization"] = f"Bearer {user_token}"
        elif use_service_token and self.settings.nexora_service_token:
            headers["Authorization"] = f"Bearer {self.settings.nexora_service_token}"

        # Only retry idempotent GETs or POSTs explicitly protected by an Idempotency-Key
        can_retry = method.upper() == "GET" or bool(idempotency_key)
        max_attempts = (self.settings.nexora_max_retries + 1) if can_retry else 1

        timeout = httpx.Timeout(
            timeout=self.settings.nexora_timeout_seconds,
            connect=self.settings.nexora_connect_timeout_seconds,
        )

        last_exc: Exception | None = None
        for attempt in range(max_attempts):
            try:
                if self._external_client is not None:
                    resp = await self._external_client.request(
                        method,
                        url,
                        headers=headers,
                        params=params,
                        json=json_body,
                        timeout=timeout,
                    )
                else:
                    async with httpx.AsyncClient(timeout=timeout) as client:
                        resp = await client.request(
                            method,
                            url,
                            headers=headers,
                            params=params,
                            json=json_body,
                        )

                if resp.status_code in (502, 503, 504) and attempt < max_attempts - 1:
                    await asyncio.sleep(0.2 * (2**attempt))
                    continue

                return self._handle_response(resp)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt < max_attempts - 1:
                    await asyncio.sleep(0.2 * (2**attempt))
                    continue
                raise ExternalServiceError(
                    "Nexora Core", "Core platform request timed out or failed."
                ) from exc

        raise ExternalServiceError("Nexora Core", str(last_exc or "Upstream failure"))

    @staticmethod
    def _handle_response(resp: httpx.Response) -> dict[str, Any]:
        if 200 <= resp.status_code < 300:
            if not resp.content:
                return {}
            return resp.json()

        detail_msg = "Core API request failed."
        try:
            body = resp.json()
            detail_msg = body.get("message") or body.get("detail") or detail_msg
        except Exception:
            pass

        if resp.status_code == 401:
            raise AuthenticationError(detail_msg)
        if resp.status_code == 403:
            raise AuthorizationError(detail_msg)
        if resp.status_code == 404:
            raise NotFoundError(detail_msg)
        if resp.status_code == 409:
            raise ConflictError(detail_msg)
        if resp.status_code in (400, 422):
            raise ValidationFailedError(detail_msg)
        raise ExternalServiceError("Nexora Core", f"HTTP {resp.status_code}: {detail_msg}")
