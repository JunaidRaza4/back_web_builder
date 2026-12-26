"""Copilot request, status, preview, approve, reject, and undo endpoints."""

from fastapi import APIRouter, Depends, Request

from app.api.dependencies import (
    get_audit_repository,
    get_current_user,
    get_editor_adapter,
    get_llm_provider,
    get_sites_adapter,
    get_task_repository,
    get_templates_adapter,
)
from app.integrations.llm.base import LLMProvider
from app.integrations.nexora.editor import NexoraEditorAdapter
from app.integrations.nexora.sites import NexoraSitesAdapter
from app.integrations.nexora.templates import NexoraTemplatesAdapter
from app.orchestrator.orchestrator import CopilotOrchestrator
from app.repositories.audit_repository import AuditRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.auth import AuthenticatedUser
from app.schemas.copilot import (
    CopilotApproveRequest,
    CopilotApproveResponse,
    CopilotBatchRequest,
    CopilotPreviewResponse,
    CopilotProposalUpdateRequest,
    CopilotRejectRequest,
    CopilotRejectResponse,
    CopilotRequestCreate,
    CopilotTaskResponse,
    CopilotUndoResponse,
    TemplateFirstGenerateRequest,
)
from app.services.approval_service import ApprovalService
from app.services.task_service import TaskService

router = APIRouter(prefix="/copilot", tags=["Copilot"])


@router.post("/requests", response_model=CopilotTaskResponse)
async def create_copilot_request(
    payload: CopilotRequestCreate,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    sites_adapter: NexoraSitesAdapter = Depends(get_sites_adapter),
    llm_provider: LLMProvider = Depends(get_llm_provider),
    task_repo: TaskRepository = Depends(get_task_repository),
    audit_repo: AuditRepository = Depends(get_audit_repository),
) -> CopilotTaskResponse:
    orchestrator = CopilotOrchestrator(
        sites_adapter=sites_adapter,
        llm_provider=llm_provider,
        task_repo=task_repo,
        audit_repo=audit_repo,
    )
    return await orchestrator.handle_request(
        payload=payload,
        user=user,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/batch", response_model=CopilotTaskResponse)
async def create_copilot_batch_request(
    payload: CopilotBatchRequest,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    sites_adapter: NexoraSitesAdapter = Depends(get_sites_adapter),
    llm_provider: LLMProvider = Depends(get_llm_provider),
    task_repo: TaskRepository = Depends(get_task_repository),
    audit_repo: AuditRepository = Depends(get_audit_repository),
) -> CopilotTaskResponse:
    orchestrator = CopilotOrchestrator(
        sites_adapter=sites_adapter,
        llm_provider=llm_provider,
        task_repo=task_repo,
        audit_repo=audit_repo,
    )
    return await orchestrator.handle_batch(
        payload=payload,
        user=user,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/generate", response_model=CopilotTaskResponse)
async def generate_template_first_site(
    payload: TemplateFirstGenerateRequest,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    sites_adapter: NexoraSitesAdapter = Depends(get_sites_adapter),
    templates_adapter: NexoraTemplatesAdapter = Depends(get_templates_adapter),
    llm_provider: LLMProvider = Depends(get_llm_provider),
    task_repo: TaskRepository = Depends(get_task_repository),
    audit_repo: AuditRepository = Depends(get_audit_repository),
) -> CopilotTaskResponse:
    orchestrator = CopilotOrchestrator(
        sites_adapter=sites_adapter,
        templates_adapter=templates_adapter,
        llm_provider=llm_provider,
        task_repo=task_repo,
        audit_repo=audit_repo,
    )
    return await orchestrator.generate_template_first(
        payload=payload,
        user=user,
        request_id=getattr(request.state, "request_id", None),
    )


@router.patch("/requests/{request_id}/proposal", response_model=CopilotTaskResponse)
async def update_copilot_proposal(
    request_id: str,
    body: CopilotProposalUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    task_repo: TaskRepository = Depends(get_task_repository),
    audit_repo: AuditRepository = Depends(get_audit_repository),
    sites_adapter: NexoraSitesAdapter = Depends(get_sites_adapter),
    editor_adapter: NexoraEditorAdapter = Depends(get_editor_adapter),
) -> CopilotTaskResponse:
    service = ApprovalService(
        task_repo=task_repo,
        audit_repo=audit_repo,
        sites_adapter=sites_adapter,
        editor_adapter=editor_adapter,
    )
    return await service.update_proposal(request_id=request_id, body=body, user=user)


@router.get("/requests/{request_id}", response_model=CopilotTaskResponse)
async def get_copilot_request(
    request_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    task_repo: TaskRepository = Depends(get_task_repository),
) -> CopilotTaskResponse:
    service = TaskService(task_repo)
    return await service.get_task(request_id=request_id, user=user)


@router.get("/requests/{request_id}/preview", response_model=CopilotPreviewResponse)
async def get_copilot_preview(
    request_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    task_repo: TaskRepository = Depends(get_task_repository),
) -> CopilotPreviewResponse:
    service = TaskService(task_repo)
    return await service.get_preview(request_id=request_id, user=user)


@router.post("/requests/{request_id}/approve", response_model=CopilotApproveResponse)
async def approve_copilot_request(
    request_id: str,
    body: CopilotApproveRequest = CopilotApproveRequest(),
    user: AuthenticatedUser = Depends(get_current_user),
    task_repo: TaskRepository = Depends(get_task_repository),
    audit_repo: AuditRepository = Depends(get_audit_repository),
    sites_adapter: NexoraSitesAdapter = Depends(get_sites_adapter),
    editor_adapter: NexoraEditorAdapter = Depends(get_editor_adapter),
) -> CopilotApproveResponse:
    service = ApprovalService(
        task_repo=task_repo,
        audit_repo=audit_repo,
        sites_adapter=sites_adapter,
        editor_adapter=editor_adapter,
    )
    return await service.approve_and_apply(request_id=request_id, body=body, user=user)


@router.post("/requests/{request_id}/reject", response_model=CopilotRejectResponse)
async def reject_copilot_request(
    request_id: str,
    body: CopilotRejectRequest = CopilotRejectRequest(),
    user: AuthenticatedUser = Depends(get_current_user),
    task_repo: TaskRepository = Depends(get_task_repository),
    audit_repo: AuditRepository = Depends(get_audit_repository),
    sites_adapter: NexoraSitesAdapter = Depends(get_sites_adapter),
    editor_adapter: NexoraEditorAdapter = Depends(get_editor_adapter),
) -> CopilotRejectResponse:
    service = ApprovalService(
        task_repo=task_repo,
        audit_repo=audit_repo,
        sites_adapter=sites_adapter,
        editor_adapter=editor_adapter,
    )
    return await service.reject(request_id=request_id, body=body, user=user)


@router.post("/requests/{request_id}/undo", response_model=CopilotUndoResponse)
async def undo_copilot_request(
    request_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    task_repo: TaskRepository = Depends(get_task_repository),
    audit_repo: AuditRepository = Depends(get_audit_repository),
    sites_adapter: NexoraSitesAdapter = Depends(get_sites_adapter),
    editor_adapter: NexoraEditorAdapter = Depends(get_editor_adapter),
) -> CopilotUndoResponse:
    service = ApprovalService(
        task_repo=task_repo,
        audit_repo=audit_repo,
        sites_adapter=sites_adapter,
        editor_adapter=editor_adapter,
    )
    return await service.undo(request_id=request_id, user=user)
