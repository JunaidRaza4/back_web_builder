"""Allow-listed editor action schemas and structured AI proposals."""

from typing import Any, Literal

from pydantic import BaseModel, Field

ALLOWED_ACTIONS = ("update_component_property",)


class ActionTarget(BaseModel):
    page_id: str = Field(min_length=1, max_length=128)
    component_id: str = Field(min_length=1, max_length=128)


class ProposedAction(BaseModel):
    """Single validated editor action targeting a verified Nexora component."""

    action: Literal["update_component_property"] = "update_component_property"
    target: ActionTarget
    property: str = Field(min_length=1, max_length=64)
    before: Any = None
    after: Any


class ActionProposal(BaseModel):
    """Structured proposal returned by EditingAgent / DeterministicEditor."""

    summary: str = Field(min_length=1, max_length=500)
    proposed_actions: list[ProposedAction] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class RequirementAnalysis(BaseModel):
    """Structured output of RequirementAnalyzer."""

    business_type: str
    goals: list[str] = Field(default_factory=list)
    target_audience: str | None = None
    required_pages: list[str] = Field(default_factory=list)
    preferred_style: str | None = None
    language: str = "en"
    constraints: list[str] = Field(default_factory=list)


class PlannedSection(BaseModel):
    section_type: str
    component_type: str
    purpose: str
    suggested_props: dict[str, Any] = Field(default_factory=dict)


class PlannedPage(BaseModel):
    slug: str
    title: str
    sections: list[PlannedSection] = Field(default_factory=list)


class WebsitePlan(BaseModel):
    """Structured output of WebsitePlanner (proposal only; Core creates actual site)."""

    recommended_template_ids: list[str] = Field(default_factory=list)
    pages: list[PlannedPage] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
