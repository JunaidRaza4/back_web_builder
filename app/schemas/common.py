"""Shared schema primitives."""

from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    loc: list[str] = Field(default_factory=list)
    msg: str


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str
    details: list[Any] = Field(default_factory=list)


class ErrorEnvelope(BaseModel):
    error: ErrorBody


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str
    version: str


class ReadinessResponse(BaseModel):
    status: str
    checks: dict[str, str]
