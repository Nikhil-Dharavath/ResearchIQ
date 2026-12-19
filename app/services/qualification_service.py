
import sqlite3

from app.schemas.qualification import (
    QualificationRequest,
    QualificationResponse,
    CriterionScore,
)
from app.services.accepted_evidence_aggregation import (
    aggregate_accepted_evidence,
)
from app.services.qualification_adapter import build_qualification_request


def qualify_from_accepted_findings(
    connection: sqlite3.Connection,
    company_id: int,
    config: dict,
) -> QualificationResponse:
    """Score a company from its human-accepted findings only."""

    aggregation = aggregate_accepted_evidence(
        connection,
        company_id,
        config["product_id"],
        config,
    )
    request = build_qualification_request(company_id, aggregation, config)

    return qualify_company(request, config)


def qualify_company(
    request: QualificationRequest,
    config: dict,
) -> QualificationResponse:

    criteria_config = config["criteria"]
    thresholds = config["thresholds"]

    assessments = {
        item.criterion: item
        for item in request.assessments
    }

    if len(assessments) != len(request.assessments):
        raise ValueError("Duplicate qualification criteria found.")

    expected = set(criteria_config.keys())
    received = set(assessments.keys())

    if received != expected:
        missing = expected - received
        unexpected = received - expected

        raise ValueError(
            f"Invalid criteria. Missing: {missing}. "
            f"Unexpected: {unexpected}."
        )

    criterion_scores = []
    total_score = 0
    maximum_assessed_score = 0
    assessed_count = 0

    for criterion, criterion_config in criteria_config.items():

        if criterion_config["type"] != "weighted":
            raise ValueError(
                f"Unsupported criterion type: "
                f"{criterion_config['type']}"
            )

        weight = criterion_config["weight"]
        assessment = assessments[criterion]

        # All evidence-bearing statuses count towards coverage.
        if assessment.status != "unknown":
            assessed_count += 1
            maximum_assessed_score += weight

        # Only unambiguous supporting evidence earns points.
        if assessment.status == "supported":
            points = weight
            total_score += points
        else:
            points = 0

        criterion_scores.append(
            CriterionScore(
                criterion=criterion,
                weight=weight,
                status=assessment.status,
                points_awarded=points,
                evidence=assessment.evidence,
                source_url=assessment.source_url,
                evidence_items=assessment.evidence_items,
            )
        )

    evidence_coverage = (
        assessed_count / len(criteria_config)
    ) * 100

    assessed_score_percentage = (
        (total_score / maximum_assessed_score) * 100
        if maximum_assessed_score > 0
        else 0
    )

    if evidence_coverage < thresholds["insufficient_evidence_coverage"]:
        qualification_level = "insufficient_evidence"
    elif assessed_score_percentage >= thresholds["high"]:
        qualification_level = "high"
    elif assessed_score_percentage >= thresholds["medium"]:
        qualification_level = "medium"
    else:
        qualification_level = "low"

    return QualificationResponse(
        company_id=request.company_id,
        total_score=total_score,
        maximum_assessed_score=maximum_assessed_score,
        assessed_score_percentage=round(
            assessed_score_percentage, 2
        ),
        evidence_coverage=round(evidence_coverage, 2),
        qualification_level=qualification_level,
        criteria=criterion_scores,
    )
