"""Schemas for content generation and SEO suggestions."""

from pydantic import BaseModel, Field


class ContentGenerateRequest(BaseModel):
    site_id: str = Field(min_length=1, max_length=128)
    page_id: str | None = Field(default=None, max_length=128)
    component_id: str | None = Field(default=None, max_length=128)
    content_type: str = Field(default="heading", max_length=64)
    instruction: str = Field(min_length=3, max_length=2000)
    tone: str = Field(default="professional", max_length=64)
    locale: str = Field(default="en", min_length=2, max_length=16)


class ContentGenerateResponse(BaseModel):
    request_id: str
    generated_text: str
    alternatives: list[str] = Field(default_factory=list)
    used_llm: bool = True


class SeoSuggestionsRequest(BaseModel):
    site_id: str = Field(min_length=1, max_length=128)
    page_id: str = Field(min_length=1, max_length=128)
    locale: str = Field(default="en", min_length=2, max_length=16)


class SeoSuggestionsResponse(BaseModel):
    request_id: str
    title: str
    meta_description: str
    keywords: list[str] = Field(default_factory=list)
