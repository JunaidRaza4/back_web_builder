"""Schemas for media/image requests."""

from typing import Literal

from pydantic import BaseModel, Field


class MediaRequestCreate(BaseModel):
    site_id: str = Field(min_length=1, max_length=128)
    action: Literal["search", "generate"] = "search"
    prompt: str = Field(min_length=3, max_length=500)
    aspect_ratio: str = Field(default="16:9", max_length=16)


class MediaAsset(BaseModel):
    media_id: str
    url: str
    alt_text: str | None = None
    width: int | None = None
    height: int | None = None
    provider: str


class MediaRequestResponse(BaseModel):
    request_id: str
    assets: list[MediaAsset] = Field(default_factory=list)
