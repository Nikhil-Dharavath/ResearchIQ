
from app.ai.evidence_aggregation import aggregate_evidence
from app.schemas.research import CompanyResearchExtraction
from app.configurations.tenderiq import TENDERIQ_QUALIFICATION_CONFIG
import pytest

def make_finding(
    title,
    finding,
    mappings,
    quote=None,
):
    return {
        "title": title,
        "finding": finding,
        "criterion_mappings": mappings,
        "evidence_quote": quote or finding,
        "confidence": "high",
    }


def test_one_finding_supports_multiple_criteria():
    extraction = CompanyResearchExtraction(
        findings=[
            make_finding(
                "Solar project experience",
                "The company completed 25 MW of solar projects.",
                [
                    {
                        "criterion": "solar_epc_fit",
                        "evidence_direction": "supports",
                    },
                    {
                        "criterion": "epc_execution_capability",
                        "evidence_direction": "supports",
                    },
                ],
            )
        ]
    )

    result = aggregate_evidence(
        extraction,
        TENDERIQ_QUALIFICATION_CONFIG,
    )

    summaries = {
        item.criterion: item
        for item in result.criteria
    }

    assert summaries["solar_epc_fit"].evidence_state == "supports"
    assert (
        summaries["epc_execution_capability"].evidence_state
        == "supports"
    )


def test_conflicting_evidence_produces_mixed_state():
    extraction = CompanyResearchExtraction(
        findings=[
            make_finding(
                "Completed solar projects",
                "The company completed 25 MW of solar projects.",
                [
                    {
                        "criterion": "epc_execution_capability",
                        "evidence_direction": "supports",
                    }
                ],
            ),
            make_finding(
                "Execution limitation",
                "The company has not executed projects above 5 MW.",
                [
                    {
                        "criterion": "epc_execution_capability",
                        "evidence_direction": "contradicts",
                    }
                ],
            ),
        ]
    )

    result = aggregate_evidence(
        extraction,
        TENDERIQ_QUALIFICATION_CONFIG,
    )

    summary = next(
        item for item in result.criteria
        if item.criterion == "epc_execution_capability"
    )

    assert summary.evidence_state == "mixed"
    assert len(summary.supporting_evidence) == 1
    assert len(summary.contradictory_evidence) == 1


def test_criterion_without_evidence():
    extraction = CompanyResearchExtraction(
        findings=[]
    )

    result = aggregate_evidence(
                            extraction,
                            TENDERIQ_QUALIFICATION_CONFIG,
                            )


    summary = next(
        item for item in result.criteria
        if item.criterion == "tender_activity"
    )

    assert summary.evidence_state == "no_evidence"
    assert summary.supporting_evidence == []
    assert summary.contradictory_evidence == []


def test_multiple_findings_are_preserved():
    extraction = CompanyResearchExtraction(
        findings=[
            make_finding(
                "First project",
                "The company completed a 10 MW project.",
                [
                    {
                        "criterion": "epc_execution_capability",
                        "evidence_direction": "supports",
                    }
                ],
            ),
            make_finding(
                "Second project",
                "The company completed a 15 MW project.",
                [
                    {
                        "criterion": "epc_execution_capability",
                        "evidence_direction": "supports",
                    }
                ],
            ),
        ]
    )

    result = aggregate_evidence(
                        extraction,
                        TENDERIQ_QUALIFICATION_CONFIG,
                        )

    summary = next(
        item for item in result.criteria
        if item.criterion == "epc_execution_capability"
    )

    assert summary.evidence_state == "supports"
    assert len(summary.supporting_evidence) == 2




def test_unknown_criterion_is_rejected():
    extraction = CompanyResearchExtraction(
        findings=[
            make_finding(
                "Unrelated finding",
                "The company manufactures electric vehicles.",
                [
                    {
                        "criterion": "electric_vehicle_manufacturing",
                        "evidence_direction": "supports",
                    }
                ],
            )
        ]
    )

    with pytest.raises(ValueError, match="Unknown criterion"):
        aggregate_evidence(
            extraction,
            TENDERIQ_QUALIFICATION_CONFIG,
        )
