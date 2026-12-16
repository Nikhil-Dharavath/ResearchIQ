
from app.schemas.evidence import (
    AcceptedEvidenceAggregationResult,
    PersistedCriterionEvidenceSummary,
    PersistedEvidenceItem,
)

from app.configurations.tenderiq import (
    TENDERIQ_QUALIFICATION_CONFIG,
)

from app.services.qualification_adapter import (
    build_qualification_request,
)


def make_aggregation(states):
    criteria = [
        PersistedCriterionEvidenceSummary(
            criterion=criterion,
            evidence_state=state,
        )
        for criterion, state in states.items()
    ]

    return AcceptedEvidenceAggregationResult(
        company_id=1,
        product_id="tenderiq",
        criteria=criteria,
    )


def test_supported_evidence_maps_to_supported():
    aggregation = make_aggregation({
        "solar_epc_fit": "supports",
    })

    request = build_qualification_request(
        company_id=1,
        aggregation=aggregation,
        config=TENDERIQ_QUALIFICATION_CONFIG,
    )

    assessment = request.assessments[0]

    assert assessment.criterion == "solar_epc_fit"
    assert assessment.status == "supported"


def test_contradictory_evidence_maps_to_contradicted():
    aggregation = make_aggregation({
        "tender_activity": "contradicts",
    })

    request = build_qualification_request(
        company_id=1,
        aggregation=aggregation,
        config=TENDERIQ_QUALIFICATION_CONFIG,
    )

    assessment = next(
        item for item in request.assessments
        if item.criterion == "tender_activity"
    )

    assert assessment.status == "contradicted"


def test_mixed_evidence_maps_to_mixed():
    aggregation = make_aggregation({
        "solar_epc_fit": "mixed",
    })

    request = build_qualification_request(
        company_id=1,
        aggregation=aggregation,
        config=TENDERIQ_QUALIFICATION_CONFIG,
    )

    assert request.assessments[0].status == "mixed"


def test_missing_criteria_are_filled_as_unknown():
    aggregation = make_aggregation({
        "solar_epc_fit": "supports",
    })

    request = build_qualification_request(
        company_id=1,
        aggregation=aggregation,
        config=TENDERIQ_QUALIFICATION_CONFIG,
    )

    assert len(request.assessments) == 6

    assessments = {
        item.criterion: item
        for item in request.assessments
    }

    assert assessments["solar_epc_fit"].status == "supported"
    assert assessments["tender_activity"].status == "unknown"
    assert assessments["recurring_tender_participation"].status == "unknown"


def test_structured_provenance_is_preserved():
    aggregation = make_aggregation({
        "solar_epc_fit": "supports",
    })

    aggregation.criteria[0].supporting_evidence = [
        PersistedEvidenceItem(
            finding_id=42,
            evidence_direction="supports",
            evidence_quote="The company completed 25 MW of solar projects.",
            source_name="Company Annual Report",
            source_url="https://example.com/annual-report",
        )
    ]

    request = build_qualification_request(
        company_id=1,
        aggregation=aggregation,
        config=TENDERIQ_QUALIFICATION_CONFIG,
    )

    assessment = request.assessments[0]

    assert len(assessment.evidence_items) == 1
    assert assessment.evidence_items[0].finding_id == 42
    assert assessment.evidence_items[0].source_name == "Company Annual Report"
    assert assessment.evidence_items[0].source_url == (
        "https://example.com/annual-report"
    )


def test_multiple_sources_do_not_create_misleading_single_source_url():
    aggregation = make_aggregation({
        "solar_epc_fit": "supports",
    })

    aggregation.criteria[0].supporting_evidence = [
        PersistedEvidenceItem(
            finding_id=42,
            evidence_direction="supports",
            evidence_quote="Completed 25 MW of projects.",
            source_name="Annual Report",
            source_url="https://example.com/annual-report",
        ),
        PersistedEvidenceItem(
            finding_id=43,
            evidence_direction="supports",
            evidence_quote="Completed another 10 MW project.",
            source_name="Project Report",
            source_url="https://example.com/project-report",
        ),
    ]

    request = build_qualification_request(
        company_id=1,
        aggregation=aggregation,
        config=TENDERIQ_QUALIFICATION_CONFIG,
    )

    assessment = request.assessments[0]

    assert len(assessment.evidence_items) == 2
    assert assessment.source_url is None


def test_company_id_mismatch_is_rejected():
    aggregation = make_aggregation({
        "solar_epc_fit": "supports",
    })

    import pytest

    with pytest.raises(ValueError, match="company_id"):
        build_qualification_request(
            company_id=2,
            aggregation=aggregation,
            config=TENDERIQ_QUALIFICATION_CONFIG,
        )
