
from app.schemas.evidence import AcceptedEvidenceAggregationResult

from app.schemas.qualification import (
    CriterionAssessment,
    QualificationEvidence,
    QualificationRequest,
)


EVIDENCE_TO_STATUS = {
    "supports": "supported",
    "contradicts": "contradicted",
    "mixed": "mixed",
    "no_evidence": "unknown",
}


def build_qualification_request(
    company_id: int,
    aggregation: AcceptedEvidenceAggregationResult,
    config: dict,
) -> QualificationRequest:

    if aggregation.company_id != company_id:
        raise ValueError(
            "Aggregation company_id does not match requested company_id."
        )

    aggregation_by_criterion = {
        summary.criterion: summary
        for summary in aggregation.criteria
    }

    assessments = []

    for criterion in config["criteria"]:

        summary = aggregation_by_criterion.get(criterion)

        if summary is None:
            status = "unknown"
            evidence_items = []
        else:
            status = EVIDENCE_TO_STATUS[summary.evidence_state]

            persisted_items = (
                summary.supporting_evidence
                + summary.contradictory_evidence
            )

            evidence_items = [
                QualificationEvidence(
                    finding_id=item.finding_id,
                    evidence_direction=item.evidence_direction,
                    evidence_quote=item.evidence_quote,
                    source_name=item.source_name,
                    source_url=item.source_url,
                )
                for item in persisted_items
            ]

        evidence_text = None

        if evidence_items:
            evidence_text = "\n".join(
                (
                    f"- {item.evidence_direction}: "
                    f"{item.evidence_quote}"
                    + (
                        f" [Source: {item.source_name}]"
                        if item.source_name else ""
                    )
                )
                for item in evidence_items
            )

        source_urls = {
            item.source_url
            for item in evidence_items
            if item.source_url
        }

        # Preserve the legacy single-URL field only when
        # there is exactly one distinct source URL.
        source_url = (
            next(iter(source_urls))
            if len(source_urls) == 1
            else None
        )

        assessments.append(
            CriterionAssessment(
                criterion=criterion,
                status=status,
                evidence=evidence_text,
                source_url=source_url,
                evidence_items=evidence_items,
            )
        )

    return QualificationRequest(
        company_id=company_id,
        assessments=assessments,
    )
