from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator


# ============================================================
# Shared types
# ============================================================

QualificationCriterion = str

EvidenceDirection = Literal[
    "supports",
    "contradicts",
    "context_only",
]

ConfidenceLevel = Literal[
    "low",
    "medium",
    "high",
]

ResearchRunStatus = Literal[
    "pending",
    "completed",
    "failed",
]

EvidenceSourceType = Literal[
    "webpage",
    "pdf",
    "document",
    "other",
]

FindingStatus = Literal[
    "pending",
    "accepted",
    "rejected",
]

CandidateStatus = Literal[
    "pending",
    "rejected",
    "promoted",
]

ValidationStatus = Literal[
    "passed",
    "failed",
    "inconclusive",
    "warning",
    "skipped",
]


# ============================================================
# Research run schemas
# ============================================================

class ResearchRunCreate(BaseModel):
    company_id: int
    product_id: str = Field(min_length=1)

    config_snapshot: dict[str, Any]
    config_hash: str = Field(min_length=1)

    model_name: str = Field(min_length=1)
    prompt_version: str | None = None


class ResearchRunResponse(BaseModel):
    id: int
    company_id: int
    product_id: str

    config_snapshot: dict[str, Any]
    config_hash: str

    model_name: str
    prompt_version: str | None

    status: ResearchRunStatus
    raw_extraction: dict[str, Any] | None

    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None

    error_message: str | None
    started_at: str
    completed_at: str | None


# ============================================================
# Evidence source schemas
# ============================================================

class EvidenceSourceCreate(BaseModel):
    source_key: str = Field(min_length=1)
    source_type: EvidenceSourceType
    source_name: str | None = None
    source_url: HttpUrl | None = None
    title: str | None = None
    content: str = Field(min_length=1)
    content_hash: str = Field(min_length=1)
    source_date: date | None = None

class ResearchRequestSource(BaseModel):
    source_key: str = Field(min_length=1)
    source_type: EvidenceSourceType
    source_name: str | None = None
    source_url: HttpUrl | None = None
    title: str | None = None
    content: str = Field(min_length=1)
    source_date: date | None = None


class CompanyResearchRequest(BaseModel):
    sources: list[ResearchRequestSource] = Field(min_length=1)

class EvidenceSourceResponse(BaseModel):
    id: int
    run_id: int

    source_key: str
    source_type: EvidenceSourceType

    source_name: str | None
    source_url: str | None
    title: str | None

    content: str
    content_hash: str

    source_date: str | None
    retrieved_at: str


# ============================================================
# Extraction candidate schemas
# ============================================================

class ExtractionCandidateCreate(BaseModel):
    run_id: int

    # Original source reference returned by the model.
    # It may be missing or unresolved.
    source_key: str | None = None

    # Resolved database source ID.
    # Nullable because attribution can fail.
    source_id: int | None = None

    # Original individual model output.
    raw_candidate: dict[str, Any]

    title: str = Field(min_length=3, max_length=250)
    finding: str = Field(min_length=10)
    evidence_quote: str = Field(min_length=3)

    confidence: ConfidenceLevel = "medium"
    status: CandidateStatus = "pending"


class ExtractionCandidateResponse(BaseModel):
    id: int
    run_id: int

    source_key: str | None
    source_id: int | None

    raw_candidate: dict[str, Any]

    title: str
    finding: str
    evidence_quote: str

    confidence: ConfidenceLevel
    status: CandidateStatus

    promoted_finding_id: int | None
    created_at: str


# ============================================================
# Candidate criterion mapping schemas
# ============================================================

class CandidateCriterionMappingCreate(BaseModel):
    candidate_id: int
    criterion: QualificationCriterion

    evidence_direction: Literal[
        "supports",
        "contradicts",
    ]


class CandidateCriterionMappingResponse(BaseModel):
    id: int
    candidate_id: int
    criterion: QualificationCriterion

    evidence_direction: Literal[
        "supports",
        "contradicts",
    ]


# ============================================================
# Candidate validation schemas
# ============================================================

class CandidateValidationResultCreate(BaseModel):
    candidate_id: int

    validation_type: str = Field(min_length=1)

    status: ValidationStatus

    result_details: dict[str, Any] | None = None
    message: str | None = None


class CandidateValidationResultResponse(BaseModel):
    id: int
    candidate_id: int

    validation_type: str
    status: ValidationStatus

    result_details: dict[str, Any] | None
    message: str | None

    validated_at: str


# ============================================================
# Accepted research finding schemas
# ============================================================

class ResearchFindingCreate(BaseModel):
    run_id: int

    # Mandatory: accepted evidence must have traceable provenance.
    source_id: int

    title: str = Field(min_length=3, max_length=250)
    finding: str = Field(min_length=10)
    evidence_quote: str = Field(min_length=3)

    confidence: ConfidenceLevel = "medium"
    status: FindingStatus = "accepted"


class ResearchFindingResponse(BaseModel):
    id: int
    run_id: int
    source_id: int

    title: str
    finding: str
    evidence_quote: str

    confidence: ConfidenceLevel
    status: FindingStatus

    created_at: str


# ============================================================
# Accepted finding-to-criterion mapping schemas
# ============================================================

class FindingCriterionMappingCreate(BaseModel):
    finding_id: int
    criterion: QualificationCriterion

    evidence_direction: Literal[
        "supports",
        "contradicts",
    ]


class FindingCriterionMappingResponse(BaseModel):
    id: int
    finding_id: int
    criterion: QualificationCriterion

    evidence_direction: Literal[
        "supports",
        "contradicts",
    ]

    created_at: str


# ============================================================
# LLM extraction schemas
# ============================================================

class CriterionEvidenceMapping(BaseModel):
    criterion: QualificationCriterion

    evidence_direction: Literal[
        "supports",
        "contradicts",
    ]


class ExtractedResearchFinding(BaseModel):
    title: str = Field(min_length=3, max_length=250)
    finding: str = Field(min_length=10)

    # Transitional: optional until the multi-source
    # extraction pipeline is implemented.
    source_key: str | None = None

    criterion_mappings: list[CriterionEvidenceMapping] = Field(
        default_factory=list
    )

    # Research-topic classifications are independent of
    # product qualification criteria.
    research_dimensions: list[str] = Field(default_factory=list)

    @field_validator("research_dimensions")
    @classmethod
    def validate_research_dimensions(cls, dimensions: list[str]) -> list[str]:
        if any(not dimension.strip() for dimension in dimensions):
            raise ValueError("Research dimension IDs cannot be blank.")

        if len(dimensions) != len(set(dimensions)):
            raise ValueError("Research dimension IDs must be unique.")

        return dimensions

    evidence_quote: str = Field(min_length=3)
    confidence: ConfidenceLevel = "medium"


class CompanyResearchExtraction(BaseModel):
    findings: list[ExtractedResearchFinding] = Field(
        default_factory=list
    )




# ============================================================
# Semantic entailment evaluation
# ============================================================

SemanticEntailmentVerdict = Literal[
    "supported",
    "contradicted",
    "insufficient",
    "ambiguous",
]


class SemanticEntailmentResult(BaseModel):
    """Structured semantic assessment of a finding against source evidence."""

    verdict: SemanticEntailmentVerdict

    # Explain the relationship between the evidence and the complete claim.
    evidence_assessment: str = Field(min_length=5)

    # Concise rationale for the verdict.
    reasoning: str = Field(min_length=10)

    # Record qualifications or unresolved limitations that affect interpretation.
    limitations: list[str] = Field(default_factory=list)


# ============================================================
# Evidence aggregation schemas
# ============================================================

class CriterionEvidenceItem(BaseModel):
    finding: ExtractedResearchFinding

    evidence_direction: Literal[
        "supports",
        "contradicts",
    ]


class CriterionEvidenceSummary(BaseModel):
    criterion: QualificationCriterion

    evidence_state: Literal[
        "supports",
        "contradicts",
        "mixed",
        "no_evidence",
    ]

    supporting_evidence: list[CriterionEvidenceItem] = Field(
        default_factory=list
    )

    contradictory_evidence: list[CriterionEvidenceItem] = Field(
        default_factory=list
    )


class EvidenceAggregationResult(BaseModel):
    criteria: list[CriterionEvidenceSummary]
