
from app.schemas.research import CompanyResearchExtraction


def test_one_finding_can_support_multiple_criteria():
    data = {
        "findings": [
            {
                "title": "Commercial solar experience",
                "finding": (
                    "The company completed 25 MW of "
                    "commercial rooftop solar projects."
                ),
                "criterion_mappings": [
                    {
                        "criterion": "solar_epc_fit",
                        "evidence_direction": "supports",
                    },
                    {
                        "criterion": "epc_execution_capability",
                        "evidence_direction": "supports",
                    },
                ],
                "evidence_quote": (
                    "completed 25 MW of commercial "
                    "rooftop solar projects"
                ),
                "confidence": "high",
            }
        ]
    }

    result = CompanyResearchExtraction.model_validate(data)

    assert len(result.findings) == 1
    assert len(result.findings[0].criterion_mappings) == 2


def test_contextual_finding_can_have_no_mappings():
    data = {
        "findings": [
            {
                "title": "Company location",
                "finding": "The company operates from Hyderabad.",
                "criterion_mappings": [],
                "evidence_quote": "operates from Hyderabad",
                "confidence": "high",
            }
        ]
    }

    result = CompanyResearchExtraction.model_validate(data)

    assert result.findings[0].criterion_mappings == []
