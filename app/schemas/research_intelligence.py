from typing import Literal

from pydantic import BaseModel


FindingStatus = Literal["accepted", "pending", "rejected"]
ConfidenceLevel = Literal["low", "medium", "high"]
EvidenceSourceType = Literal["webpage", "pdf", "document", "other"]


class ResearchFindingIntelligenceResponse(BaseModel):
    """Finding plus company context, source provenance, and review metadata."""

    finding_id: int
    run_id: int
    company_id: int
    company_name: str

    source_id: int
    title: str
    finding: str
    evidence_quote: str
    confidence: ConfidenceLevel
    status: FindingStatus
    created_at: str

    source_type: EvidenceSourceType
    source_name: str | None = None
    source_url: str | None = None
    source_title: str | None = None
    source_date: str | None = None
    retrieved_at: str

    candidate_id: int | None = None
    human_review_decision: str | None = None
    human_review_rationale: str | None = None
    reviewer_label: str | None = None
    reviewed_at: str | None = None

    research_dimensions: list[str]
