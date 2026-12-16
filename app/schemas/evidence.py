
from pydantic import BaseModel

from typing import Literal


EvidenceDirection = Literal["supports", "contradicts"]

EvidenceState = Literal[
    "supports",
    "contradicts",
    "mixed",
    "no_evidence",
]


class PersistedEvidenceItem(BaseModel):
    finding_id: int
    evidence_direction: EvidenceDirection
    evidence_quote: str
    source_name: str | None = None
    source_url: str | None = None


class PersistedCriterionEvidenceSummary(BaseModel):
    criterion: str
    evidence_state: EvidenceState

    supporting_evidence: list[PersistedEvidenceItem] = []
    contradictory_evidence: list[PersistedEvidenceItem] = []


class AcceptedEvidenceAggregationResult(BaseModel):
    company_id: int
    product_id: str
    criteria: list[PersistedCriterionEvidenceSummary]
