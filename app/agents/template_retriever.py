"""Template Retriever: deterministic template search, caching & ranking via Nexora Catalog API."""

import hashlib
import json

from app.core.cache import shared_cache
from app.integrations.nexora.templates import NexoraTemplatesAdapter
from app.schemas.templates import TemplateDetail, TemplateSearchResponse, TemplateSummary


class TemplateRetriever:
    """Retrieves, caches, and ranks templates deterministically without calling an LLM."""

    def __init__(self, adapter: NexoraTemplatesAdapter) -> None:
        self.adapter = adapter

    async def search(
        self,
        *,
        user_token: str,
        correlation_id: str | None = None,
        q: str | None = None,
        category: str | None = None,
        industry: str | None = None,
        style: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> TemplateSearchResponse:
        cache_payload = json.dumps(
            {"q": q, "category": category, "industry": industry, "style": style, "page": page, "page_size": page_size},
            sort_keys=True,
        )
        cache_key = f"tpl_search:{hashlib.sha256(cache_payload.encode()).hexdigest()}"
        cached = await shared_cache.get(cache_key)
        if cached is not None:
            return TemplateSearchResponse.model_validate(cached)

        result = await self.adapter.search_templates(
            user_token=user_token,
            correlation_id=correlation_id,
            q=q,
            category=category,
            industry=industry,
            style=style,
            page=page,
            page_size=page_size,
        )
        await shared_cache.set(cache_key, result.model_dump())
        return result

    async def get_by_id(
        self,
        template_id: str,
        *,
        user_token: str,
        correlation_id: str | None = None,
    ) -> TemplateDetail:
        cache_key = f"tpl_detail:{template_id}"
        cached = await shared_cache.get(cache_key)
        if cached is not None:
            return TemplateDetail.model_validate(cached)

        detail = await self.adapter.get_template(
            template_id,
            user_token=user_token,
            correlation_id=correlation_id,
        )
        await shared_cache.set(cache_key, detail.model_dump())
        return detail

    @staticmethod
    def rank_templates(
        templates: list[TemplateSummary],
        *,
        business_type: str | None = None,
        style: str | None = None,
        keywords: list[str] | None = None,
    ) -> list[TemplateSummary]:
        """Score and rank templates deterministically (0 LLM calls)."""
        kw_set = {k.lower() for k in (keywords or []) if k}
        if business_type:
            kw_set.update(business_type.lower().split())
        if style:
            kw_set.add(style.lower())

        def _score(tpl: TemplateSummary) -> int:
            score = 0
            haystack = " ".join(
                filter(
                    None,
                    [tpl.name, tpl.category, tpl.industry, tpl.style, " ".join(tpl.tags)],
                )
            ).lower()
            for kw in kw_set:
                if kw in haystack:
                    score += 10
            if style and tpl.style and style.lower() == tpl.style.lower():
                score += 15
            if business_type and tpl.industry and business_type.lower() in tpl.industry.lower():
                score += 20
            return score

        return sorted(templates, key=_score, reverse=True)
