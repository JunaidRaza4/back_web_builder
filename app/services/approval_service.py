"""Approval, rejection, Core Editor apply, and undo service."""

import uuid

from app.core.exceptions import AppError, ConflictError
from app.integrations.nexora.editor import NexoraEditorAdapter
from app.integrations.nexora.sites import NexoraSitesAdapter
from app.orchestrator.orchestrator import _normalize_pages
from app.repositories.audit_repository import AuditRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.actions import ActionProposal, ProposedAction
from app.schemas.auth import AuthenticatedUser
from app.schemas.copilot import (
    CopilotApproveRequest,
    CopilotApproveResponse,
    CopilotProposalUpdateRequest,
    CopilotRejectRequest,
    CopilotRejectResponse,
    CopilotTaskResponse,
    CopilotUndoResponse,
    TaskStatus,
)
from app.validators.action_validator import validate_action_proposal
from app.validators.permission_validator import verify_site_access


class ApprovalService:
    def __init__(
        self,
        *,
        task_repo: TaskRepository,
        audit_repo: AuditRepository,
        sites_adapter: NexoraSitesAdapter,
        editor_adapter: NexoraEditorAdapter,
    ) -> None:
        self.task_repo = task_repo
        self.audit_repo = audit_repo
        self.sites_adapter = sites_adapter
        self.editor_adapter = editor_adapter

    async def approve_and_apply(
        self,
        *,
        request_id: str,
        body: CopilotApproveRequest,
        user: AuthenticatedUser,
    ) -> CopilotApproveResponse:
        record = await self.task_repo.get_for_tenant(request_id=request_id, org_id=user.org_id)

        # Idempotent return if already applied
        if record.status == TaskStatus.APPLIED.value:
            return CopilotApproveResponse(
                request_id=record.request_id,
                status=TaskStatus.APPLIED,
                new_revision=record.new_revision,
                can_undo=bool(record.undo_token),
            )

        if record.status != TaskStatus.AWAITING_APPROVAL.value:
            raise ConflictError(f"Cannot approve task in '{record.status}' state.")

        if (
            body.expected_base_revision is not None
            and record.base_revision is not None
            and body.expected_base_revision != record.base_revision
        ):
            raise ConflictError("Site revision changed since preview; please re-run Copilot request.")

        # Re-verify site ownership & permissions
        site_data = await self.sites_adapter.get_site(
            site_id=record.site_id,
            user_token=user.raw_token,
            correlation_id=request_id,
        )
        verify_site_access(user=user, site_data=site_data, required_permission="sites:edit")

        if (
            record.base_revision is not None
            and site_data.get("revision") is not None
            and site_data.get("revision") != record.base_revision
        ):
            raise ConflictError("Site was modified in Nexora Core since preview was generated.")

        # Re-validate actions before applying
        pages_by_id = _normalize_pages(site_data, None)
        if not pages_by_id and record.page_id:
            page_data = await self.sites_adapter.get_page(
                site_id=record.site_id,
                page_id=record.page_id,
                user_token=user.raw_token,
                correlation_id=request_id,
            )
            pages_by_id = _normalize_pages(site_data, page_data)

        proposal = ActionProposal(
            summary=record.summary or "Approved edit",
            proposed_actions=[
                ProposedAction.model_validate(a) for a in (record.proposed_actions_json or [])
            ],
        )
        validate_action_proposal(proposal=proposal, pages_by_id=pages_by_id)

        idempotency_key = record.idempotency_key or f"apply-{record.request_id}-{uuid.uuid4().hex[:8]}"
        record = await self.task_repo.transition_status(
            record,
            new_status=TaskStatus.APPROVED,
            idempotency_key=idempotency_key,
        )

        try:
            apply_result = await self.editor_adapter.apply_actions(
                site_id=record.site_id,
                base_revision=record.base_revision,
                actions=record.proposed_actions_json,
                user_token=user.raw_token,
                idempotency_key=idempotency_key,
                correlation_id=request_id,
            )
        except AppError as exc:
            await self.task_repo.transition_status(
                record,
                new_status=TaskStatus.FAILED,
                error_message=exc.message,
            )
            await self.audit_repo.record_event(
                request_id=request_id,
                org_id=user.org_id,
                user_id=user.user_id,
                site_id=record.site_id,
                event_type="apply_failed",
                details={"error": exc.message},
            )
            raise

        new_revision = apply_result.get("new_revision")
        undo_token = apply_result.get("undo_token")
        record = await self.task_repo.transition_status(
            record,
            new_status=TaskStatus.APPLIED,
            new_revision=new_revision,
            undo_token=undo_token,
        )
        await self.audit_repo.record_event(
            request_id=request_id,
            org_id=user.org_id,
            user_id=user.user_id,
            site_id=record.site_id,
            event_type="proposal_applied",
            details={"new_revision": new_revision, "can_undo": bool(undo_token)},
        )

        return CopilotApproveResponse(
            request_id=record.request_id,
            status=TaskStatus.APPLIED,
            new_revision=new_revision,
            can_undo=bool(undo_token),
        )

    async def update_proposal(
        self,
        *,
        request_id: str,
        body: CopilotProposalUpdateRequest,
        user: AuthenticatedUser,
    ) -> CopilotTaskResponse:
        """Allow user to edit a pending previewed proposal before approving/saving."""
        record = await self.task_repo.get_for_tenant(request_id=request_id, org_id=user.org_id)
        if record.status != TaskStatus.AWAITING_APPROVAL.value:
            raise ConflictError(f"Cannot edit proposal while task is in '{record.status}' state.")

        site_data = await self.sites_adapter.get_site(
            site_id=record.site_id,
            user_token=user.raw_token,
            correlation_id=request_id,
        )
        verify_site_access(user=user, site_data=site_data, required_permission="sites:edit")
        pages_by_id = _normalize_pages(site_data, None)
        if not pages_by_id and record.page_id:
            page_data = await self.sites_adapter.get_page(
                site_id=record.site_id,
                page_id=record.page_id,
                user_token=user.raw_token,
                correlation_id=request_id,
            )
            pages_by_id = _normalize_pages(site_data, page_data)

        edited = ActionProposal(
            summary=body.summary or record.summary or "User-edited proposal",
            proposed_actions=body.proposed_actions,
        )
        validated = validate_action_proposal(proposal=edited, pages_by_id=pages_by_id)

        record.summary = validated.summary
        record.proposed_actions_json = [a.model_dump() for a in validated.proposed_actions]
        await self.task_repo.session.commit()
        await self.task_repo.session.refresh(record)

        await self.audit_repo.record_event(
            request_id=request_id,
            org_id=user.org_id,
            user_id=user.user_id,
            site_id=record.site_id,
            event_type="proposal_edited_by_user",
            details={"action_count": len(validated.proposed_actions)},
        )

        return CopilotTaskResponse(
            request_id=record.request_id,
            status=TaskStatus(record.status),
            task_type=record.task_type,
            summary=record.summary,
            proposed_actions=validated.proposed_actions,
            warnings=list(record.warnings_json or []),
            requires_approval=True,
            used_llm=bool(record.used_llm),
            created_at=record.created_at,
            updated_at=record.updated_at,
        )

    async def reject(
        self,
        *,
        request_id: str,
        body: CopilotRejectRequest,
        user: AuthenticatedUser,
    ) -> CopilotRejectResponse:
        record = await self.task_repo.get_for_tenant(request_id=request_id, org_id=user.org_id)
        if record.status != TaskStatus.AWAITING_APPROVAL.value:
            raise ConflictError(f"Cannot reject task in '{record.status}' state.")

        record = await self.task_repo.transition_status(record, new_status=TaskStatus.REJECTED)
        await self.audit_repo.record_event(
            request_id=request_id,
            org_id=user.org_id,
            user_id=user.user_id,
            site_id=record.site_id,
            event_type="proposal_rejected",
            details={"reason": body.reason or ""},
        )
        return CopilotRejectResponse(request_id=record.request_id, status=TaskStatus.REJECTED)

    async def undo(
        self,
        *,
        request_id: str,
        user: AuthenticatedUser,
    ) -> CopilotUndoResponse:
        record = await self.task_repo.get_for_tenant(request_id=request_id, org_id=user.org_id)
        if record.status != TaskStatus.APPLIED.value:
            raise ConflictError(f"Cannot undo task in '{record.status}' state.")
        if not record.undo_token:
            raise ConflictError("Core Editor API did not provide an undo_token for this action.")

        site_data = await self.sites_adapter.get_site(
            site_id=record.site_id,
            user_token=user.raw_token,
            correlation_id=request_id,
        )
        verify_site_access(user=user, site_data=site_data, required_permission="sites:edit")

        undo_result = await self.editor_adapter.undo_action(
            site_id=record.site_id,
            undo_token=record.undo_token,
            user_token=user.raw_token,
            idempotency_key=f"undo-{record.request_id}",
            correlation_id=request_id,
        )
        new_revision = undo_result.get("new_revision")
        record = await self.task_repo.transition_status(
            record,
            new_status=TaskStatus.UNDONE,
            new_revision=new_revision,
        )
        await self.audit_repo.record_event(
            request_id=request_id,
            org_id=user.org_id,
            user_id=user.user_id,
            site_id=record.site_id,
            event_type="proposal_undone",
            details={"new_revision": new_revision},
        )
        return CopilotUndoResponse(
            request_id=record.request_id,
            status=TaskStatus.UNDONE,
            new_revision=new_revision,
        )
