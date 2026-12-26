"""Template catalog schemas (aligned with Nexora Core Template Catalog API)."""

from pydantic import BaseModel, Field


class TemplateSummary(BaseModel):
    template_id: str
    name: str
    category: str | None = None
    industry: str | None = None
    style: str | None = None
    tags: list[str] = Field(default_factory=list)
    thumbnail_url: str | None = None


class TemplateDetail(TemplateSummary):
    description: str | None = None
    supported_pages: list[str] = Field(default_factory=list)
    schema_version: str | None = None


class TemplateSearchResponse(BaseModel):
    items: list[TemplateSummary] = Field(default_factory=list)
    page: int
    page_size: int
    total: int
