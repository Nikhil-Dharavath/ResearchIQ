
import pytest


from app.configurations.tenderiq import (
    TENDERIQ_QUALIFICATION_CONFIG,
)

from app.schemas.qualification import (
    QualificationRequest,
    CriterionAssessment,
    QualificationEvidence,
)

from app.services.qualification_service import qualify_company


CRITERIA = [
    "solar_epc_fit",
    "tender_activity",
    "recurring_tender_participation",
    "dedicated_bidding_team",
    "epc_execution_capability",
    "indian_market_presence",
]


def make_request(status="supported"):
    assessments = [
        CriterionAssessment(
            criterion=criterion,
            status=status,
            evidence=f"Evidence for {criterion}",
            source_url="https://example.com",
        )
        for criterion in CRITERIA
    ]

    return QualificationRequest(
        company_id=1,
        assessments=assessments,
    )


def test_all_criteria_supported():
    request = make_request("supported")

    result = qualify_company(
                            request,
                            TENDERIQ_QUALIFICATION_CONFIG,
                            )
    assert result.total_score == 100
    assert result.maximum_assessed_score == 100
    assert result.assessed_score_percentage == 100
    assert result.evidence_coverage == 100
    assert result.qualification_level == "high"


def test_all_criteria_contradicted():
    request = make_request("contradicted")

    result = qualify_company(
                                request,
                                TENDERIQ_QUALIFICATION_CONFIG,
                            )

    assert result.total_score == 0
    assert result.maximum_assessed_score == 100
    assert result.evidence_coverage == 100
    assert result.qualification_level == "low"


def test_unknown_criterion_is_not_penalised():
    request = make_request("supported")

    request.assessments[2].status = "unknown"

    result = qualify_company(
                                request,
                                TENDERIQ_QUALIFICATION_CONFIG,
                            )

    assert result.total_score == 80
    assert result.maximum_assessed_score == 80
    assert result.assessed_score_percentage == 100
    assert result.evidence_coverage == pytest.approx(83.33, abs=0.01)


def test_insufficient_evidence():
    request = make_request("unknown")

    request.assessments[0].status = "supported"
    request.assessments[1].status = "supported"

    result = qualify_company(
                                request,
                                TENDERIQ_QUALIFICATION_CONFIG,
                            )

    assert result.total_score == 45
    assert result.assessed_score_percentage == 100
    assert result.evidence_coverage == pytest.approx(33.33, abs=0.01)
    assert result.qualification_level == "insufficient_evidence"


def test_duplicate_criteria_rejected():
    request = make_request()

    request.assessments.append(request.assessments[0])

    with pytest.raises(ValueError, match="Duplicate"):
        qualify_company(
            request,
            TENDERIQ_QUALIFICATION_CONFIG,
        )


def test_missing_criteria_rejected():
    request = make_request()

    request.assessments.pop()

    with pytest.raises(ValueError, match="Missing"):
        qualify_company(
            request,
            TENDERIQ_QUALIFICATION_CONFIG,
        )



def test_exactly_50_percent_evidence_coverage():
    request = make_request("unknown")

    request.assessments[0].status = "supported"
    request.assessments[1].status = "supported"
    request.assessments[2].status = "supported"

    result = qualify_company(
        request,
        TENDERIQ_QUALIFICATION_CONFIG,
    )

    assert result.evidence_coverage == 50
    assert result.assessed_score_percentage == 100
    assert result.qualification_level == "high"



def test_mixed_evidence_counts_towards_coverage_but_awards_zero_points():
    request = make_request("supported")

    request.assessments[1].status = "mixed"

    result = qualify_company(
        request,
        TENDERIQ_QUALIFICATION_CONFIG,
    )

    assert result.total_score == 75
    assert result.maximum_assessed_score == 100
    assert result.assessed_score_percentage == 75
    assert result.evidence_coverage == 100

    mixed_score = next(
        item for item in result.criteria
        if item.criterion == "tender_activity"
    )

    assert mixed_score.status == "mixed"
    assert mixed_score.points_awarded == 0


def test_mixed_evidence_is_not_treated_as_missing():
    request = make_request("unknown")

    request.assessments[0].status = "supported"
    request.assessments[1].status = "mixed"

    result = qualify_company(
        request,
        TENDERIQ_QUALIFICATION_CONFIG,
    )

    assert result.total_score == 20
    assert result.maximum_assessed_score == 45
    assert result.evidence_coverage == pytest.approx(33.33, abs=0.01)

    # 20 / 45 * 100
    assert result.assessed_score_percentage == pytest.approx(
        44.44, abs=0.01
    )


def test_structured_evidence_provenance_is_preserved():
    request = make_request("supported")

    evidence_item = QualificationEvidence(
        finding_id=42,
        evidence_direction="supports",
        evidence_quote="The company completed 25 MW of solar projects.",
        source_name="Company Annual Report",
        source_url="https://example.com/annual-report",
    )

    request.assessments[0].evidence_items = [evidence_item]

    result = qualify_company(
        request,
        TENDERIQ_QUALIFICATION_CONFIG,
    )

    assessment = next(
        item for item in result.criteria
        if item.criterion == "solar_epc_fit"
    )

    assert len(assessment.evidence_items) == 1
    assert assessment.evidence_items[0].finding_id == 42
    assert assessment.evidence_items[0].evidence_direction == "supports"
    assert assessment.evidence_items[0].source_name == "Company Annual Report"
    assert assessment.evidence_items[0].source_url == (
        "https://example.com/annual-report"
    )
