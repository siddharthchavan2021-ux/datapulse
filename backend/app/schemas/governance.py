from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

DecisionValue = Literal["approved", "rejected", "needs_review"]


class GovernanceDecisionCreate(BaseModel):
    decision: DecisionValue
    reviewer_name: str = Field(..., min_length=1, max_length=120)
    reviewer_note: str = Field(..., min_length=1, max_length=1500)

    @field_validator("reviewer_name")
    @classmethod
    def validate_reviewer_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Reviewer name must be at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("reviewer_note")
    @classmethod
    def validate_reviewer_note(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError(
                "Please provide a meaningful reviewer note (at least 10 characters)."
            )
        return cleaned


class GovernanceDecisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    finding_id: int
    decision: str
    reviewer_name: str
    reviewer_note: str
    decided_at: datetime
    is_human_decision: bool


class GovernanceAuditItemRead(BaseModel):
    id: int
    finding_id: int
    finding_title: str
    asset_slug: str
    asset_name: str
    decision: str
    reviewer_name: str
    reviewer_note: str
    decided_at: datetime
    is_human_decision: bool


class GovernanceFindingSummaryRead(BaseModel):
    id: int
    finding_key: str
    asset_id: int
    asset_slug: str
    asset_name: str
    schema_name: str
    domain: str
    category: str
    severity: str
    title: str
    explanation: str
    suggested_action: str
    source_modules: list[str]
    current_status: str
    is_automated_suggestion: bool
    is_synthetic: bool
    decision_count: int
    latest_decision: GovernanceDecisionRead | None
    created_at: datetime
    updated_at: datetime


class GovernanceFindingDetailRead(GovernanceFindingSummaryRead):
    evidence_snapshot: dict
    decisions: list[GovernanceDecisionRead]


class GovernanceSummaryCounts(BaseModel):
    total_findings: int
    pending_count: int
    completed_count: int
    approved_count: int
    rejected_count: int
    needs_review_count: int


class GovernanceFacetAsset(BaseModel):
    slug: str
    name: str


class GovernanceFindingListResponse(BaseModel):
    items: list[GovernanceFindingSummaryRead]
    summary: GovernanceSummaryCounts
    assets: list[GovernanceFacetAsset]
    severities: list[str]
    statuses: list[str]
    auth_note: str
    is_synthetic_dataset: bool


class GovernanceHistoryResponse(BaseModel):
    items: list[GovernanceAuditItemRead]
    total: int
    auth_note: str
    is_synthetic_dataset: bool
