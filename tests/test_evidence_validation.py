
from app.ai.evidence_validation import validate_evidence_quotes
from app.schemas.research import CompanyResearchExtraction


def test_valid_evidence_quote():
    source = """
    The company has completed 25 MW of commercial and
    industrial rooftop solar projects.
    """

    extraction = CompanyResearchExtraction(
        findings=[
            {
                "title": "Commercial solar experience",
                "finding": (
                    "The company completed 25 MW of "
                    "commercial rooftop solar projects."
                ),
                "criterion_mappings": [],
                "evidence_quote": (
                    "The company has completed 25 MW of commercial "
                    "and industrial rooftop solar projects."
                ),
                "confidence": "high",
            }
        ]
    )

    errors = validate_evidence_quotes(extraction, source)

    assert errors == []


def test_invalid_evidence_quote():
    source = "The company operates from Hyderabad."

    extraction = CompanyResearchExtraction(
        findings=[
            {
                "title": "Commercial solar experience",
                "finding": (
                    "The company completed 25 MW of solar projects."
                ),
                "criterion_mappings": [],
                "evidence_quote": "The company completed 25 MW of projects.",
                "confidence": "high",
            }
        ]
    )

    errors = validate_evidence_quotes(extraction, source)

    assert len(errors) == 1
    assert "not found" in errors[0]


def test_multiple_findings_are_validated():
    source = """
    The company operates from Hyderabad.
    It provides solar installation services.
    """

    extraction = CompanyResearchExtraction(
        findings=[
            {
                "title": "Company location",
                "finding": "The company operates from Hyderabad.",
                "criterion_mappings": [],
                "evidence_quote": "The company operates from Hyderabad.",
                "confidence": "high",
            },
            {
                "title": "Solar services",
                "finding": "The company provides solar services.",
                "criterion_mappings": [],
                "evidence_quote": "It provides solar installation services.",
                "confidence": "high",
            },
            {
                "title": "Tender participation",
                "finding": "The company participates in government tenders.",
                "criterion_mappings": [],
                "evidence_quote": "The company participates in government tenders.",
                "confidence": "high",
            },
        ]
    )

    errors = validate_evidence_quotes(extraction, source)

    assert len(errors) == 1
    assert "Finding 3" in errors[0]
