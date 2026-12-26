"""Repository for immutable AI audit log records, token metrics, and cost tracking."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.database import AuditLogRecord


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record_event(
        self,
        *,
        request_id: str,
        org_id: str,
        user_id: str,
        event_type: str,
        site_id: str | None = None,
        agent_or_service: str | None = None,
        llm_provider: str | None = None,
        llm_model: str | None = None,
        model_route: str | None = None,
        usage_known: bool = True,
        prompt_tokens: int | None = 0,
        completion_tokens: int | None = 0,
        tokens_used: int | None = 0,
        estimated_cost_usd: float | None = 0.0,
        cache_hit: bool = False,
        latency_ms: int = 0,
        details: dict | None = None,
    ) -> AuditLogRecord:
        entry = AuditLogRecord(
            request_id=request_id,
            org_id=org_id,
            user_id=user_id,
            site_id=site_id,
            event_type=event_type,
            agent_or_service=agent_or_service,
            llm_provider=llm_provider,
            llm_model=llm_model,
            model_route=model_route,
            usage_known=1 if usage_known else 0,
            prompt_tokens=prompt_tokens or 0,
            completion_tokens=completion_tokens or 0,
            tokens_used=tokens_used or 0,
            estimated_cost_usd=estimated_cost_usd or 0.0,
            cache_hit=1 if cache_hit else 0,
            latency_ms=latency_ms,
            details_json=details or {},
        )
        self.session.add(entry)
        await self.session.commit()
        return entry

    async def get_org_usage_totals(self, *, org_id: str) -> dict[str, int | float]:
        stmt = select(
            func.count(AuditLogRecord.id),
            func.coalesce(func.sum(AuditLogRecord.prompt_tokens), 0),
            func.coalesce(func.sum(AuditLogRecord.completion_tokens), 0),
            func.coalesce(func.sum(AuditLogRecord.tokens_used), 0),
            func.coalesce(func.sum(AuditLogRecord.estimated_cost_usd), 0.0),
            func.coalesce(func.sum(AuditLogRecord.cache_hit), 0),
            func.coalesce(func.sum(1 - AuditLogRecord.usage_known), 0),
        ).where(AuditLogRecord.org_id == org_id)
        row = (await self.session.execute(stmt)).one()
        return {
            "total_requests": int(row[0] or 0),
            "prompt_tokens": int(row[1] or 0),
            "completion_tokens": int(row[2] or 0),
            "total_tokens": int(row[3] or 0),
            "total_cost_usd": round(float(row[4] or 0.0), 6),
            "cache_hits": int(row[5] or 0),
            "unknown_usage_requests": int(row[6] or 0),
        }
