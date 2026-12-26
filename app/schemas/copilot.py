"""Copilot request, task lifecycle, preview, approve, reject, and undo schemas."""

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.actions import ProposedAction, WebsitePlan


class TaskStatus(StrEnum):
    RECEIVED = "received"
    PROCESSING = "processing"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPLIED = "applied"
    UNDONE = "undone"
    FAILED = "failed"


VALID_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.RECEIVED: {TaskStatus.PROCESSING, TaskStatus.FAILED},
    TaskStatus.PROCESSING: {TaskStatus.AWAITING_APPROVAL, TaskStatus.FAILED},
    TaskStatus.AWAITING_APPROVAL: {TaskStatus.APPROVED, TaskStatus.REJECTED, TaskStatus.FAILED},
    TaskStatus.APPROVED: {TaskStatus.APPLIED, TaskStatus.FAILED},
    TaskStatus.APPLIED: {TaskStatus.UNDONE},
    TaskStatus.REJECTED: set(),
    TaskStatus.UNDONE: set(),
    TaskStatus.FAILED: set(),
}


class CopilotRequestCreate(BaseModel):
    site_id: str = Field(min_length=1, max_length=128)
    page_id: str | None = Field(default=None, max_length=128)
    component_id: str | None = Field(default=None, max_length=128)
    prompt: str = Field(min_length=3, max_length=2000)
    locale: str = Field(default="en", min_length=2, max_length=16)


class CopilotBatchRequest(BaseModel):
    site_id: str = Field(min_length=1, max_length=128)
    page_id: str | None = Field(default=None, max_length=128)
    prompts: list[str] = Field(min_length=1, max_length=10)
    locale: str = Field(default="en", min_length=2, max_length=16)


class TemplateFirstGenerateRequest(BaseModel):
    business_brief: str = Field(min_length=5, max_length=2000)
    industry: str | None = Field(default=None, max_length=64)
    style: str | None = Field(default=None, max_length=64)
    locale: str = Field(default="en", min_length=2, max_length=16)
    use_llm: bool = True


class CopilotProposalUpdateRequest(BaseModel):
    summary: str | None = Field(default=None, min_length=1, max_length=500)
    proposed_actions: list[ProposedAction] = Field(min_length=1)


class CopilotTaskResponse(BaseModel):
    request_id: str
    status: TaskStatus
    task_type: str
    summary: str | None = None
    proposed_actions: list[ProposedAction] = Field(default_factory=list)
    website_plan: WebsitePlan | None = None
    warnings: list[str] = Field(default_factory=list)
    requires_approval: bool = True
    used_llm: bool = False
    cache_hit: bool = False
    error: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PreviewDiffEntry(BaseModel):
    page_id: str
    component_id: str
    action: str
    property: str
    before: Any
    after: Any


class CopilotPreviewResponse(BaseModel):
    request_id: str
    site_id: str
    base_revision: int | None = None
    summary: str
    diffs: list[PreviewDiffEntry] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class CopilotApproveRequest(BaseModel):
    expected_base_revision: int | None = None


class CopilotApproveResponse(BaseModel):
    request_id: str
    status: TaskStatus
    new_revision: int | None = None
    can_undo: bool = False


class CopilotRejectRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class CopilotRejectResponse(BaseModel):
    request_id: str
    status: TaskStatus


class CopilotUndoResponse(BaseModel):
    request_id: str
    status: TaskStatus
    new_revision: int | None = None
