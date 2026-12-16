from app.schemas.research import (
    CompanyResearchExtraction,
    CriterionEvidenceItem,
    CriterionEvidenceSummary,
    EvidenceAggregationResult,
)


def aggregate_evidence(
    extraction: CompanyResearchExtraction,
    config: dict,
) -> EvidenceAggregationResult:

    criteria = config["criteria"]

    evidence_buckets = {
        criterion: {
            "supports": [],
            "contradicts": [],
        }
        for criterion in criteria
    }

    # Distribute each finding across its mapped criteria.
    for finding in extraction.findings:

        for mapping in finding.criterion_mappings:

            if mapping.criterion not in evidence_buckets:
                raise ValueError(
                    f"Unknown criterion '{mapping.criterion}' "
                    f"for product '{config['product_id']}'."
                )

            evidence_item = CriterionEvidenceItem(
                finding=finding,
                evidence_direction=mapping.evidence_direction,
            )

            evidence_buckets[mapping.criterion][
                mapping.evidence_direction
            ].append(evidence_item)

    # Produce one consolidated summary for every configured criterion.
    summaries = []

    for criterion in criteria:

        supporting = evidence_buckets[criterion]["supports"]
        contradictory = evidence_buckets[criterion]["contradicts"]

        if supporting and contradictory:
            evidence_state = "mixed"
        elif supporting:
            evidence_state = "supports"
        elif contradictory:
            evidence_state = "contradicts"
        else:
            evidence_state = "no_evidence"

        summaries.append(
            CriterionEvidenceSummary(
                criterion=criterion,
                evidence_state=evidence_state,
                supporting_evidence=supporting,
                contradictory_evidence=contradictory,
            )
        )

    return EvidenceAggregationResult(criteria=summaries)