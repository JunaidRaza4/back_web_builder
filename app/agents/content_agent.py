"""Content Agent: generates or rewrites website copy and SEO metadata."""

from pydantic import BaseModel, Field

from app.integrations.llm.base import LLMProvider, LLMResult


class _GeneratedCopy(BaseModel):
    generated_text: str
    alternatives: list[str] = Field(default_factory=list)


class _GeneratedSeo(BaseModel):
    title: str
    meta_description: str
    keywords: list[str] = Field(default_factory=list)


class ContentAgent:
    """Generates copy or SEO suggestions using only relevant component/page context."""

    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm

    async def generate_copy(
        self,
        *,
        content_type: str,
        instruction: str,
        tone: str,
        locale: str,
        current_text: str | None = None,
    ) -> tuple[_GeneratedCopy, LLMResult]:
        system_prompt = (
            "You are a professional website copywriter. Generate concise, engaging copy "
            "matching the requested tone and locale."
        )
        user_prompt = (
            f"Content type: {content_type}\nTone: {tone}\nLocale: {locale}\n"
            f"Current text: {current_text or 'N/A'}\nInstruction: {instruction}"
        )
        return await self.llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=_GeneratedCopy,
        )

    async def suggest_seo(
        self, *, page_title: str, page_summary: str, locale: str
    ) -> tuple[_GeneratedSeo, LLMResult]:
        system_prompt = "You are an SEO specialist. Suggest a concise title, meta description, and keywords."
        user_prompt = f"Locale: {locale}\nPage title: {page_title}\nPage summary: {page_summary}"
        return await self.llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=_GeneratedSeo,
        )
