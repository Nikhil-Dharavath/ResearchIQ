
from typing import Any, Literal

from pydantic import BaseModel, Field


ReviewDecision = Literal["accepted", "rejected"]

ReviewQueueType = Literal[
    "candidate",
    "finding",
]


class ReviewDecisionCreate(BaseModel):
    decision: ReviewDecision
    rationale: str = Field(min_length=1)
    reviewer_label: str = Field(min_length=1)


class ReviewDecisionResponse(BaseModel):
    candidate_id: int
    finding_id: int | None
    decision: ReviewDecision
    status: ReviewDecision


class ReviewQueueItem(BaseModel):
    review_type: ReviewQueueType

    candidate_id: int
    finding_id: int | None

    run_id: int
    company_id: int
    company_name: str

    source_id: int | None
    source_name: str | None
    source_url: str | None

    title: str
    finding: str
    evidence_quote: str
    confidence: str

    candidate_status: str
    finding_status: str | None

    validation_statuses: dict[str, str]

    created_at: str


class ReviewQueueResponse(BaseModel):
    items: list[ReviewQueueItem]
    total: int
