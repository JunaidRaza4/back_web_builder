"""Nexora Core Template Catalog API adapter."""

from app.integrations.nexora.client import NexoraCoreClient
from app.schemas.templates import TemplateDetail, TemplateSearchResponse, TemplateSummary


class NexoraTemplatesAdapter:
    def __init__(self, client: NexoraCoreClient) -> None:
        self.client = client

    async def search_templates(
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
        params = {
            k: v
            for k, v in {
                "q": q,
                "category": category,
                "industry": industry,
                "style": style,
                "page": page,
                "page_size": page_size,
            }.items()
            if v is not None
        }
        data = await self.client.request(
            "GET",
            "/core/api/templates",
            user_token=user_token,
            correlation_id=correlation_id,
            params=params,
        )
        items = [TemplateSummary.model_validate(item) for item in data.get("items", [])]
        return TemplateSearchResponse(
            items=items,
            page=data.get("page", page),
            page_size=data.get("page_size", page_size),
            total=data.get("total", len(items)),
        )

    async def get_template(
        self,
        template_id: str,
        *,
        user_token: str,
        correlation_id: str | None = None,
    ) -> TemplateDetail:
        data = await self.client.request(
            "GET",
            f"/core/api/templates/{template_id}",
            user_token=user_token,
            correlation_id=correlation_id,
        )
        return TemplateDetail.model_validate(data)
