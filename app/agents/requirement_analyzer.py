"""Requirement Analyzer: extracts structured business brief requirements."""

from app.integrations.llm.base import LLMProvider, LLMResult
from app.schemas.actions import RequirementAnalysis


class RequirementAnalyzer:
    """Converts a business brief into a strict RequirementAnalysis schema."""

    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm

    async def analyze(self, *, prompt: str, locale: str = "en") -> tuple[RequirementAnalysis, LLMResult]:
        system_prompt = (
            "You are a Website Requirement Analyzer. Extract structured business type, goals, "
            "target audience, required pages, visual style, language, and constraints."
        )
        user_prompt = f"Locale: {locale}\nBusiness brief:\n{prompt}"
        return await self.llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=RequirementAnalysis,
        )
