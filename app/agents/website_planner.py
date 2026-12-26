"""Website Planner: proposes a structured page/section/component plan."""

import json
from typing import Any

from app.integrations.llm.base import LLMProvider, LLMResult
from app.schemas.actions import RequirementAnalysis, WebsitePlan


class WebsitePlanner:
    """Generates a structured WebsitePlan constrained to verified Nexora component types."""

    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm

    async def plan(
        self,
        *,
        analysis: RequirementAnalysis,
        available_component_types: list[str],
        candidate_template_ids: list[str],
    ) -> tuple[WebsitePlan, LLMResult]:
        system_prompt = (
            "You are a Website Planner. Propose a structured page and section plan using ONLY "
            "the provided component types and template IDs. Never invent component types."
        )
        context: dict[str, Any] = {
            "analysis": analysis.model_dump(),
            "allowed_component_types": available_component_types,
            "candidate_template_ids": candidate_template_ids,
        }
        return await self.llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=json.dumps(context),
            response_model=WebsitePlan,
            route="coding",
        )
