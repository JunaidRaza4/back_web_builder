"""Central Orchestrator coordinating context retrieval, caching, batching, template-first generation, and validation."""

import hashlib
import time
import uuid
from typing import Any

from app.agents.editing_agent import DeterministicEditingService, EditingAgent
from app.agents.requirement_analyzer import RequirementAnalyzer
from app.agents.template_retriever import TemplateRetriever
from app.agents.website_planner import WebsitePlanner
from app.core.cache import shared_cache
from app.core.config import get_settings
from app.core.exceptions import AppError, ValidationFailedError
from app.integrations.llm.base import LLMProvider
from app.integrations.nexora.sites import NexoraSitesAdapter
from app.integrations.nexora.templates import NexoraTemplatesAdapter
from app.orchestrator.classifier import TaskIntent, classify_prompt
from app.repositories.audit_repository import AuditRepository
from app.repositories.database import CopilotTaskRecord
from app.repositories.task_repository import TaskRepository
from app.schemas.actions import (
    ActionProposal,
    PlannedPage,
    PlannedSection,
    ProposedAction,
    RequirementAnalysis,
    WebsitePlan,
)
from app.schemas.auth import AuthenticatedUser
from app.schemas.copilot import (
    CopilotBatchRequest,
    CopilotRequestCreate,
    CopilotTaskResponse,
    TaskStatus,
    TemplateFirstGenerateRequest,
)
from app.validators.action_validator import validate_action_proposal
from app.validators.permission_validator import verify_site_access


def _normalize_pages(site_data: dict[str, Any], page_data: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    pages_by_id: dict[str, dict[str, Any]] = {}
    if page_data:
        pid = str(page_data.get("id") or page_data.get("page_id") or "")
        if pid:
            pages_by_id[pid] = page_data
    for p in site_data.get("pages", []) or []:
        if isinstance(p, dict):
            pid = str(p.get("id") or p.get("page_id") or "")
            if pid and pid not in pages_by_id:
                pages_by_id[pid] = p
    return pages_by_id


class CopilotOrchestrator:
    """Executes Copilot edit, batch, and template-first generation workflows."""

    def __init__(
        self,
        *,
        sites_adapter: NexoraSitesAdapter,
        llm_provider: LLMProvider,
        task_repo: TaskRepository,
        audit_repo: AuditRepository,
        templates_adapter: NexoraTemplatesAdapter | None = None,
    ) -> None:
        self.sites_adapter = sites_adapter
        self.llm_provider = llm_provider
        self.task_repo = task_repo
        self.audit_repo = audit_repo
        self.templates_adapter = templates_adapter
        self.deterministic_editor = DeterministicEditingService()
        self.editing_agent = EditingAgent(llm_provider)

    async def handle_request(
        self,
        *,
        payload: CopilotRequestCreate,
        user: AuthenticatedUser,
        request_id: str | None = None,
    ) -> CopilotTaskResponse:
        req_id = request_id or f"req_{uuid.uuid4().hex[:16]}"
        start = time.perf_counter()

        record = CopilotTaskRecord(
            request_id=req_id,
            org_id=user.org_id,
            tenant_id=user.tenant_id,
            user_id=user.user_id,
            site_id=payload.site_id,
            page_id=payload.page_id,
            status=TaskStatus.RECEIVED.value,
            task_type="edit",
            prompt=payload.prompt,
        )
        record = await self.task_repo.create(record)
        record = await self.task_repo.transition_status(record, new_status=TaskStatus.PROCESSING)

        try:
            site_data = await self.sites_adapter.get_site(
                site_id=payload.site_id,
                user_token=user.raw_token,
                correlation_id=req_id,
            )
            verify_site_access(user=user, site_data=site_data, required_permission="sites:edit")

            page_data = None
            if payload.page_id:
                page_data = await self.sites_adapter.get_page(
                    site_id=payload.site_id,
                    page_id=payload.page_id,
                    user_token=user.raw_token,
                    correlation_id=req_id,
                )

            pages_by_id = _normalize_pages(site_data, page_data)
            base_revision = site_data.get("revision")

            det_proposal = self.deterministic_editor.try_build_proposal(
                prompt=payload.prompt,
                pages_by_id=pages_by_id,
                preferred_page_id=payload.page_id,
                preferred_component_id=payload.component_id,
            )
            intent = classify_prompt(payload.prompt, has_deterministic_match=det_proposal is not None)
            record.task_type = intent.value

            used_llm = False
            cache_hit = False
            usage_known = True
            llm_provider_name: str | None = None
            llm_model_name: str | None = None
            model_route: str | None = None
            prompt_tokens: int | None = 0
            completion_tokens: int | None = 0
            tokens_used: int | None = 0
            estimated_cost_usd: float | None = 0.0

            resolved_coding_model = get_settings().resolve_model_for_route("coding") or "default"
            cache_key = (
                f"copilot:v1:{user.org_id}:{user.user_id}:{payload.site_id}:{payload.page_id or ''}:"
                f"{base_revision or 0}:{resolved_coding_model}:{hashlib.sha256(payload.prompt.encode()).hexdigest()}"
            )

            if det_proposal is not None:
                proposal: ActionProposal = det_proposal
                agent_name = "DeterministicEditingService"
            elif intent in (TaskIntent.LLM_EDIT, TaskIntent.CONTENT_GENERATION):
                cached = await shared_cache.get(cache_key)
                if cached is not None:
                    proposal = ActionProposal.model_validate(cached)
                    cache_hit = True
                    agent_name = "ProposalCache"
                else:
                    proposal, llm_meta = await self.editing_agent.propose_edit(
                        prompt=payload.prompt,
                        pages_by_id=pages_by_id,
                        preferred_page_id=payload.page_id,
                        preferred_component_id=payload.component_id,
                        locale=payload.locale,
                    )
                    used_llm = True
                    usage_known = llm_meta.usage_known
                    llm_provider_name = llm_meta.provider
                    llm_model_name = llm_meta.model
                    model_route = llm_meta.route
                    prompt_tokens = llm_meta.prompt_tokens
                    completion_tokens = llm_meta.completion_tokens
                    tokens_used = llm_meta.tokens_used
                    estimated_cost_usd = llm_meta.estimated_cost_usd
                    agent_name = "EditingAgent"
            else:
                raise ValidationFailedError(
                    f"Request classified as '{intent.value}' is not supported on /copilot/requests; use the dedicated endpoint.",
                    code="UNSUPPORTED_COPILOT_INTENT",
                )

            validated = validate_action_proposal(proposal=proposal, pages_by_id=pages_by_id)
            if used_llm and not cache_hit:
                await shared_cache.set(cache_key, validated.model_dump())

            actions_dicts = [a.model_dump() for a in validated.proposed_actions]
            record = await self.task_repo.transition_status(
                record,
                new_status=TaskStatus.AWAITING_APPROVAL,
                summary=validated.summary,
                proposed_actions=actions_dicts,
                warnings=validated.warnings,
                base_revision=base_revision,
                used_llm=used_llm,
            )

            latency_ms = int((time.perf_counter() - start) * 1000)
            await self.audit_repo.record_event(
                request_id=req_id,
                org_id=user.org_id,
                user_id=user.user_id,
                site_id=payload.site_id,
                event_type="proposal_created",
                agent_or_service=agent_name,
                llm_provider=llm_provider_name,
                llm_model=llm_model_name,
                model_route=model_route,
                usage_known=usage_known,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                tokens_used=tokens_used,
                estimated_cost_usd=estimated_cost_usd,
                cache_hit=cache_hit,
                latency_ms=latency_ms,
                details={"intent": intent.value, "action_count": len(actions_dicts)},
            )

            return CopilotTaskResponse(
                request_id=record.request_id,
                status=TaskStatus(record.status),
                task_type=record.task_type,
                summary=record.summary,
                proposed_actions=validated.proposed_actions,
                warnings=validated.warnings,
                requires_approval=True,
                used_llm=used_llm,
                cache_hit=cache_hit,
                created_at=record.created_at,
                updated_at=record.updated_at,
            )

        except AppError as exc:
            await self.task_repo.transition_status(
                record,
                new_status=TaskStatus.FAILED,
                error_message=exc.message,
            )
            await self.audit_repo.record_event(
                request_id=req_id,
                org_id=user.org_id,
                user_id=user.user_id,
                site_id=payload.site_id,
                event_type="proposal_failed",
                details={"code": exc.code, "message": exc.message},
            )
            raise

    async def handle_batch(
        self,
        *,
        payload: CopilotBatchRequest,
        user: AuthenticatedUser,
        request_id: str | None = None,
    ) -> CopilotTaskResponse:
        """Process multiple instructions with a single Core context fetch & minimal LLM calls."""
        req_id = request_id or f"req_{uuid.uuid4().hex[:16]}"
        start = time.perf_counter()

        record = CopilotTaskRecord(
            request_id=req_id,
            org_id=user.org_id,
            tenant_id=user.tenant_id,
            user_id=user.user_id,
            site_id=payload.site_id,
            page_id=payload.page_id,
            status=TaskStatus.RECEIVED.value,
            task_type="batch_edit",
            prompt=" | ".join(payload.prompts),
        )
        record = await self.task_repo.create(record)
        record = await self.task_repo.transition_status(record, new_status=TaskStatus.PROCESSING)

        try:
            site_data = await self.sites_adapter.get_site(
                site_id=payload.site_id,
                user_token=user.raw_token,
                correlation_id=req_id,
            )
            verify_site_access(user=user, site_data=site_data, required_permission="sites:edit")

            page_data = None
            if payload.page_id:
                page_data = await self.sites_adapter.get_page(
                    site_id=payload.site_id,
                    page_id=payload.page_id,
                    user_token=user.raw_token,
                    correlation_id=req_id,
                )

            pages_by_id = _normalize_pages(site_data, page_data)
            base_revision = site_data.get("revision")

            collected_actions: list[ProposedAction] = []
            remaining_prompts: list[str] = []
            for p in payload.prompts:
                det = self.deterministic_editor.try_build_proposal(
                    prompt=p,
                    pages_by_id=pages_by_id,
                    preferred_page_id=payload.page_id,
                )
                if det is not None:
                    collected_actions.extend(det.proposed_actions)
                else:
                    remaining_prompts.append(p)

            used_llm = False
            tokens_used = 0
            prompt_tokens = 0
            completion_tokens = 0
            cost_usd = 0.0
            llm_provider_name = None
            llm_model_name = None

            if remaining_prompts:
                combined_prompt = "\n".join(f"- {p}" for p in remaining_prompts)
                llm_prop, llm_meta = await self.editing_agent.propose_edit(
                    prompt=combined_prompt,
                    pages_by_id=pages_by_id,
                    preferred_page_id=payload.page_id,
                    locale=payload.locale,
                )
                collected_actions.extend(llm_prop.proposed_actions)
                used_llm = True
                tokens_used = llm_meta.tokens_used
                prompt_tokens = llm_meta.prompt_tokens
                completion_tokens = llm_meta.completion_tokens
                cost_usd = llm_meta.estimated_cost_usd
                llm_provider_name = llm_meta.provider
                llm_model_name = llm_meta.model

            merged = ActionProposal(
                summary=f"Batched update ({len(collected_actions)} action(s))",
                proposed_actions=collected_actions,
                warnings=[],
            )
            validated = validate_action_proposal(proposal=merged, pages_by_id=pages_by_id)
            actions_dicts = [a.model_dump() for a in validated.proposed_actions]

            record = await self.task_repo.transition_status(
                record,
                new_status=TaskStatus.AWAITING_APPROVAL,
                summary=validated.summary,
                proposed_actions=actions_dicts,
                warnings=validated.warnings,
                base_revision=base_revision,
                used_llm=used_llm,
            )
            latency_ms = int((time.perf_counter() - start) * 1000)
            await self.audit_repo.record_event(
                request_id=req_id,
                org_id=user.org_id,
                user_id=user.user_id,
                site_id=payload.site_id,
                event_type="batch_proposal_created",
                agent_or_service="BatchOrchestrator",
                llm_provider=llm_provider_name,
                llm_model=llm_model_name,
                model_route="coding" if used_llm else None,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                tokens_used=tokens_used,
                estimated_cost_usd=cost_usd,
                latency_ms=latency_ms,
                details={"total_prompts": len(payload.prompts), "llm_prompts": len(remaining_prompts)},
            )
            return CopilotTaskResponse(
                request_id=record.request_id,
                status=TaskStatus(record.status),
                task_type=record.task_type,
                summary=record.summary,
                proposed_actions=validated.proposed_actions,
                warnings=validated.warnings,
                requires_approval=True,
                used_llm=used_llm,
                created_at=record.created_at,
                updated_at=record.updated_at,
            )
        except AppError as exc:
            await self.task_repo.transition_status(record, new_status=TaskStatus.FAILED, error_message=exc.message)
            raise

    async def generate_template_first(
        self,
        *,
        payload: TemplateFirstGenerateRequest,
        user: AuthenticatedUser,
        request_id: str | None = None,
    ) -> CopilotTaskResponse:
        """Template-first website generation: search & rank templates deterministically, then plan."""
        if self.templates_adapter is None:
            raise ValidationFailedError("Template adapter not configured.", code="MISSING_ADAPTER")

        req_id = request_id or f"req_{uuid.uuid4().hex[:16]}"
        start = time.perf_counter()

        record = CopilotTaskRecord(
            request_id=req_id,
            org_id=user.org_id,
            tenant_id=user.tenant_id,
            user_id=user.user_id,
            site_id="template_plan",
            status=TaskStatus.RECEIVED.value,
            task_type="template_first_generation",
            prompt=payload.business_brief,
        )
        record = await self.task_repo.create(record)
        record = await self.task_repo.transition_status(record, new_status=TaskStatus.PROCESSING)

        try:
            res_meta = None
            plan_meta = None
            used_llm = False

            # 1. Analyze brief (skip LLM when structured industry & style are provided or use_llm=False)
            if (payload.industry and payload.style) or not payload.use_llm:
                analysis = RequirementAnalysis(
                    business_type=payload.industry or "general",
                    goals=[payload.business_brief[:120]],
                    required_pages=["home"],
                    preferred_style=payload.style,
                    language=payload.locale,
                )
            else:
                analysis, res_meta = await RequirementAnalyzer(self.llm_provider).analyze(
                    prompt=payload.business_brief,
                    locale=payload.locale,
                )
                used_llm = True

            # 2. Deterministic template search & ranking (0 LLM calls)
            retriever = TemplateRetriever(self.templates_adapter)
            catalog = await retriever.search(
                user_token=user.raw_token,
                correlation_id=req_id,
                industry=payload.industry or analysis.business_type,
                style=payload.style or analysis.preferred_style,
                page=1,
                page_size=20,
            )
            ranked = retriever.rank_templates(
                catalog.items,
                business_type=analysis.business_type,
                style=payload.style or analysis.preferred_style,
                keywords=analysis.required_pages,
            )
            candidate_ids = [t.template_id for t in ranked[:3]]

            # 3. Propose structured template-first website plan
            if payload.use_llm:
                plan, plan_meta = await WebsitePlanner(self.llm_provider).plan(
                    analysis=analysis,
                    available_component_types=["hero", "section", "text", "button", "image"],
                    candidate_template_ids=candidate_ids,
                )
                used_llm = True
            else:
                plan = WebsitePlan(
                    recommended_template_ids=candidate_ids,
                    pages=[
                        PlannedPage(
                            slug="/",
                            title="Home",
                            sections=[
                                PlannedSection(
                                    section_type="hero",
                                    component_type="hero",
                                    purpose="Primary headline from selected template",
                                )
                            ],
                        )
                    ],
                    notes=["Deterministic template-first plan (0 LLM calls)."],
                )

            metas = [m for m in (res_meta, plan_meta) if m is not None]
            usage_known = all(m.usage_known for m in metas) if metas else True
            prompt_tokens = sum(m.prompt_tokens or 0 for m in metas) if usage_known else None
            completion_tokens = sum(m.completion_tokens or 0 for m in metas) if usage_known else None
            total_tokens = sum(m.tokens_used or 0 for m in metas) if usage_known else None
            total_cost = round(sum(m.estimated_cost_usd or 0.0 for m in metas), 6) if usage_known else None

            summary = f"Template-first plan using {', '.join(plan.recommended_template_ids or candidate_ids or ['default'])}"

            record = await self.task_repo.transition_status(
                record,
                new_status=TaskStatus.AWAITING_APPROVAL,
                summary=summary,
                proposed_actions=[],
                warnings=[],
                used_llm=used_llm,
            )
            await self.audit_repo.record_event(
                request_id=req_id,
                org_id=user.org_id,
                user_id=user.user_id,
                event_type="template_first_plan_created",
                agent_or_service="WebsitePlanner" if plan_meta else "DeterministicTemplatePlanner",
                llm_provider=plan_meta.provider if plan_meta else None,
                llm_model=plan_meta.model if plan_meta else None,
                model_route="coding" if plan_meta else None,
                usage_known=usage_known,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                tokens_used=total_tokens,
                estimated_cost_usd=total_cost,
                latency_ms=int((time.perf_counter() - start) * 1000),
                details={"candidate_template_ids": candidate_ids},
            )

            return CopilotTaskResponse(
                request_id=record.request_id,
                status=TaskStatus(record.status),
                task_type=record.task_type,
                summary=record.summary,
                proposed_actions=[],
                website_plan=plan,
                warnings=[],
                requires_approval=True,
                used_llm=used_llm,
                created_at=record.created_at,
                updated_at=record.updated_at,
            )
        except AppError as exc:
            await self.task_repo.transition_status(record, new_status=TaskStatus.FAILED, error_message=exc.message)
            raise
