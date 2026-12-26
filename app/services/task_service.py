"""Task query and preview diff builder service."""

from app.core.exceptions import ConflictError
from app.repositories.task_repository import TaskRepository
from app.schemas.actions import ProposedAction
from app.schemas.auth import AuthenticatedUser
from app.schemas.copilot import (
    CopilotPreviewResponse,
    CopilotTaskResponse,
    PreviewDiffEntry,
    TaskStatus,
)


class TaskService:
    def __init__(self, task_repo: TaskRepository) -> None:
        self.task_repo = task_repo

    async def get_task(self, *, request_id: str, user: AuthenticatedUser) -> CopilotTaskResponse:
        record = await self.task_repo.get_for_tenant(request_id=request_id, org_id=user.org_id)
        actions = [ProposedAction.model_validate(a) for a in (record.proposed_actions_json or [])]
        return CopilotTaskResponse(
            request_id=record.request_id,
            status=TaskStatus(record.status),
            task_type=record.task_type,
            summary=record.summary,
            proposed_actions=actions,
            warnings=list(record.warnings_json or []),
            requires_approval=True,
            used_llm=bool(record.used_llm),
            error=record.error_message,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )

    async def get_preview(self, *, request_id: str, user: AuthenticatedUser) -> CopilotPreviewResponse:
        record = await self.task_repo.get_for_tenant(request_id=request_id, org_id=user.org_id)
        if record.status not in (
            TaskStatus.AWAITING_APPROVAL.value,
            TaskStatus.APPROVED.value,
            TaskStatus.APPLIED.value,
        ):
            raise ConflictError(f"Preview unavailable while task is in '{record.status}' state.")

        diffs = [
            PreviewDiffEntry(
                page_id=a["target"]["page_id"],
                component_id=a["target"]["component_id"],
                action=a["action"],
                property=a["property"],
                before=a.get("before"),
                after=a["after"],
            )
            for a in (record.proposed_actions_json or [])
        ]
        return CopilotPreviewResponse(
            request_id=record.request_id,
            site_id=record.site_id,
            base_revision=record.base_revision,
            summary=record.summary or "",
            diffs=diffs,
            warnings=list(record.warnings_json or []),
        )
