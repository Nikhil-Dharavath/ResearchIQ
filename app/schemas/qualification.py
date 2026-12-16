
from pydantic import BaseModel, Field
from typing import Literal


EvidenceDirection = Literal["supports", "contradicts"]

QualificationStatus = Literal[
    "supported",
    "contradicted",
    "mixed",
    "unknown",
]


class QualificationEvidence(BaseModel):
    finding_id: int

    evidence_direction: EvidenceDirection

    evidence_quote: str

    source_name: str | None = None
    source_url: str | None = None


class CriterionAssessment(BaseModel):
    criterion: str

    status: QualificationStatus

    # Retained for compatibility with existing consumers.
    evidence: str | None = None
    source_url: str | None = None

    # Structured provenance for every accepted evidence item.
    evidence_items: list[QualificationEvidence] = Field(
        default_factory=list
    )


class QualificationRequest(BaseModel):
    company_id: int

    assessments: list[CriterionAssessment]


class CriterionScore(BaseModel):
    criterion: str
    weight: int

    status: QualificationStatus

    points_awarded: float

    # Retained for compatibility with existing consumers.
    evidence: str | None = None
    source_url: str | None = None

    evidence_items: list[QualificationEvidence] = Field(
        default_factory=list
    )


class QualificationResponse(BaseModel):
    company_id: int

    total_score: float
    maximum_assessed_score: float
    assessed_score_percentage: float
    evidence_coverage: float

    qualification_level: Literal[
        "high",
        "medium",
        "low",
        "insufficient_evidence",
    ]

    criteria: list[CriterionScore]


QUALIFICATION_CRITERIA = {
    "solar_epc_fit": 20,
    "tender_activity": 25,
    "recurring_tender_participation": 20,
    "dedicated_bidding_team": 15,
    "epc_execution_capability": 10,
    "indian_market_presence": 10,
}
