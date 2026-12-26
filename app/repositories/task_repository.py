"""Tenant-scoped repository for Copilot task persistence."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.repositories.database import CopilotTaskRecord
from app.schemas.copilot import TaskStatus, VALID_TRANSITIONS


class TaskRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, record: CopilotTaskRecord) -> CopilotTaskRecord:
        self.session.add(record)
        await self.session.commit()
        await self.session.refresh(record)
        return record

    async def get_for_tenant(self, *, request_id: str, org_id: str) -> CopilotTaskRecord:
        stmt = select(CopilotTaskRecord).where(
            CopilotTaskRecord.request_id == request_id,
            CopilotTaskRecord.org_id == org_id,
        )
        result = await self.session.execute(stmt)
        record = result.scalar_one_or_none()
        if record is None:
            raise NotFoundError(f"Copilot request '{request_id}' not found.")
        return record

    async def transition_status(
        self,
        record: CopilotTaskRecord,
        *,
        new_status: TaskStatus,
        summary: str | None = None,
        proposed_actions: list[dict] | None = None,
        warnings: list[str] | None = None,
        base_revision: int | None = None,
        new_revision: int | None = None,
        undo_token: str | None = None,
        used_llm: bool | None = None,
        error_message: str | None = None,
        idempotency_key: str | None = None,
    ) -> CopilotTaskRecord:
        current = TaskStatus(record.status)
        if new_status not in VALID_TRANSITIONS.get(current, set()):
            raise ConflictError(
                f"Invalid state transition from '{current.value}' to '{new_status.value}'."
            )
        record.status = new_status.value
        if summary is not None:
            record.summary = summary
        if proposed_actions is not None:
            record.proposed_actions_json = proposed_actions
        if warnings is not None:
            record.warnings_json = warnings
        if base_revision is not None:
            record.base_revision = base_revision
        if new_revision is not None:
            record.new_revision = new_revision
        if undo_token is not None:
            record.undo_token = undo_token
        if used_llm is not None:
            record.used_llm = 1 if used_llm else 0
        if error_message is not None:
            record.error_message = error_message
        if idempotency_key is not None:
            record.idempotency_key = idempotency_key
        record.updated_at = datetime.now(timezone.utc)

        await self.session.commit()
        await self.session.refresh(record)
        return record
