"""FastAPI dependencies for auth, rate limiting, adapters, and repositories."""

from fastapi import Depends, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.middleware import enforce_rate_limit
from app.core.security import authenticate_bearer_token
from app.integrations.llm.base import LLMProvider
from app.integrations.llm.provider import ConfigurableLLMProvider
from app.integrations.nexora.auth import NexoraAuthAdapter
from app.integrations.nexora.client import NexoraCoreClient
from app.integrations.nexora.editor import NexoraEditorAdapter
from app.integrations.nexora.media import NexoraMediaAdapter
from app.integrations.nexora.sites import NexoraSitesAdapter
from app.integrations.nexora.templates import NexoraTemplatesAdapter
from app.integrations.nexora.usage import NexoraUsageAdapter
from app.repositories.audit_repository import AuditRepository
from app.repositories.database import get_db_session
from app.repositories.task_repository import TaskRepository
from app.schemas.auth import AuthenticatedUser


def get_core_client(settings: Settings = Depends(get_settings)) -> NexoraCoreClient:
    return NexoraCoreClient(settings=settings)


def get_llm_provider(settings: Settings = Depends(get_settings)) -> LLMProvider:
    return ConfigurableLLMProvider(settings=settings)


bearer_scheme = HTTPBearer(
    scheme_name="BearerAuth",
    description="Enter your Nexora access token.",
    auto_error=False,
)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    settings: Settings = Depends(get_settings),
    core_client: NexoraCoreClient = Depends(get_core_client),
) -> AuthenticatedUser:
    auth_header = (
        f"{credentials.scheme} {credentials.credentials}"
        if credentials is not None
        else request.headers.get("Authorization")
    )
    auth_adapter = NexoraAuthAdapter(core_client)
    correlation_id = getattr(request.state, "request_id", None)
    user = await authenticate_bearer_token(
        authorization_header=auth_header,
        settings=settings,
        introspect_fn=lambda tok: auth_adapter.introspect_token(tok, correlation_id=correlation_id),
    )
    await enforce_rate_limit(f"{user.org_id}:{user.user_id}")
    return user


def get_templates_adapter(
    core_client: NexoraCoreClient = Depends(get_core_client),
) -> NexoraTemplatesAdapter:
    return NexoraTemplatesAdapter(core_client)


def get_sites_adapter(
    core_client: NexoraCoreClient = Depends(get_core_client),
) -> NexoraSitesAdapter:
    return NexoraSitesAdapter(core_client)


def get_editor_adapter(
    core_client: NexoraCoreClient = Depends(get_core_client),
) -> NexoraEditorAdapter:
    return NexoraEditorAdapter(core_client)


def get_media_adapter(
    core_client: NexoraCoreClient = Depends(get_core_client),
) -> NexoraMediaAdapter:
    return NexoraMediaAdapter(core_client)


def get_usage_adapter(
    core_client: NexoraCoreClient = Depends(get_core_client),
) -> NexoraUsageAdapter:
    return NexoraUsageAdapter(core_client)


def get_task_repository(
    session: AsyncSession = Depends(get_db_session),
) -> TaskRepository:
    return TaskRepository(session)


def get_audit_repository(
    session: AsyncSession = Depends(get_db_session),
) -> AuditRepository:
    return AuditRepository(session)
