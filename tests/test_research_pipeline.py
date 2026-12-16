
from types import SimpleNamespace

import pytest

from app.ai import research_pipeline


@pytest.fixture
def source_material():
    return """
SOURCE KEY: SRC-001
SOURCE NAME: Company Website

SOURCE CONTENT:
Hartek Group operates in solar EPC.
The company executes renewable energy projects.
"""


@pytest.fixture
def extraction():
    return SimpleNamespace(findings=[])


@pytest.fixture
def mock_response(extraction):
    return SimpleNamespace(
        output_parsed=extraction,
        usage=SimpleNamespace(
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
        ),
    )


@pytest.fixture
def product_config():
    return {
        "product_id": "tenderiq",
        "criteria": {
            "solar_epc_fit": {
                "description": "Company operates in solar EPC.",
                "weight": 20,
                "type": "weighted",
            },
            "tender_activity": {
                "description": "Company participates in relevant tenders.",
                "weight": 25,
                "type": "weighted",
            },
        },
    }


def test_general_extraction_does_not_require_product_config(
    monkeypatch,
    source_material,
    mock_response,
):
    calls = {}

    def fake_parse(**kwargs):
        calls.update(kwargs)
        return mock_response

    monkeypatch.setattr(
        research_pipeline.client.responses,
        "parse",
        fake_parse,
    )

    monkeypatch.setattr(
        research_pipeline,
        "validate_evidence_quotes",
        lambda extraction, source: [],
    )

    result = research_pipeline.extract_company_research(
        source_material=source_material,
    )

    assert result["is_valid"] is True
    assert result["aggregation"] is None
    assert result["usage"]["total_tokens"] == 150

    assert "TenderIQ" not in calls["instructions"]
    assert "qualification criteria" not in calls["instructions"].lower()

    assert calls["text_format"] == (
        research_pipeline.CompanyResearchExtraction
    )


def test_general_extraction_does_not_call_evidence_aggregation(
    monkeypatch,
    source_material,
    mock_response,
):
    monkeypatch.setattr(
        research_pipeline.client.responses,
        "parse",
        lambda **kwargs: mock_response,
    )

    monkeypatch.setattr(
        research_pipeline,
        "validate_evidence_quotes",
        lambda extraction, source: [],
    )

    def unexpected_aggregation(*args, **kwargs):
        raise AssertionError(
            "General extraction must not perform product-specific aggregation."
        )

    monkeypatch.setattr(
        research_pipeline,
        "aggregate_evidence",
        unexpected_aggregation,
    )

    result = research_pipeline.extract_company_research(
        source_material=source_material,
    )

    assert result["aggregation"] is None
    assert result["is_valid"] is True


def test_general_extraction_returns_quote_validation_errors(
    monkeypatch,
    source_material,
    mock_response,
):
    errors = [
        {
            "finding_index": 0,
            "error": "Quotation not found in source material.",
        }
    ]

    monkeypatch.setattr(
        research_pipeline.client.responses,
        "parse",
        lambda **kwargs: mock_response,
    )

    monkeypatch.setattr(
        research_pipeline,
        "validate_evidence_quotes",
        lambda extraction, source: errors,
    )

    result = research_pipeline.extract_company_research(
        source_material=source_material,
    )

    assert result["is_valid"] is False
    assert result["evidence_errors"] == errors
    assert result["aggregation"] is None


def test_general_extraction_raises_when_model_returns_no_extraction(
    monkeypatch,
    source_material,
):
    response = SimpleNamespace(
        output_parsed=None,
        usage=SimpleNamespace(
            input_tokens=100,
            output_tokens=0,
            total_tokens=100,
        ),
    )

    monkeypatch.setattr(
        research_pipeline.client.responses,
        "parse",
        lambda **kwargs: response,
    )

    with pytest.raises(
        ValueError,
        match="structured research extraction",
    ):
        research_pipeline.extract_company_research(
            source_material=source_material,
        )


def test_product_research_uses_supplied_product_criteria(
    monkeypatch,
    source_material,
    mock_response,
    product_config,
):
    calls = {}

    def fake_parse(**kwargs):
        calls.update(kwargs)
        return mock_response

    expected_aggregation = object()

    monkeypatch.setattr(
        research_pipeline.client.responses,
        "parse",
        fake_parse,
    )

    monkeypatch.setattr(
        research_pipeline,
        "validate_evidence_quotes",
        lambda extraction, source: [],
    )

    def fake_aggregate(extraction, config):
        assert config == product_config
        return expected_aggregation

    monkeypatch.setattr(
        research_pipeline,
        "aggregate_evidence",
        fake_aggregate,
    )

    result = research_pipeline.research_company(
        source_material=source_material,
        config=product_config,
    )

    assert result["is_valid"] is True
    assert result["aggregation"] is expected_aggregation

    assert "tenderiq" in calls["instructions"]
    assert "solar_epc_fit" in calls["instructions"]
    assert "tender_activity" in calls["instructions"]


def test_product_research_skips_aggregation_when_quotes_fail(
    monkeypatch,
    source_material,
    mock_response,
    product_config,
):
    errors = ["Invalid quotation"]

    monkeypatch.setattr(
        research_pipeline.client.responses,
        "parse",
        lambda **kwargs: mock_response,
    )

    monkeypatch.setattr(
        research_pipeline,
        "validate_evidence_quotes",
        lambda extraction, source: errors,
    )

    def unexpected_aggregation(*args, **kwargs):
        raise AssertionError(
            "Aggregation must not run when quotation validation fails."
        )

    monkeypatch.setattr(
        research_pipeline,
        "aggregate_evidence",
        unexpected_aggregation,
    )

    result = research_pipeline.research_company(
        source_material=source_material,
        config=product_config,
    )

    assert result["is_valid"] is False
    assert result["evidence_errors"] == errors
    assert result["aggregation"] is None


def test_product_research_raises_when_model_returns_no_extraction(
    monkeypatch,
    source_material,
    product_config,
):
    response = SimpleNamespace(
        output_parsed=None,
        usage=SimpleNamespace(
            input_tokens=100,
            output_tokens=0,
            total_tokens=100,
        ),
    )

    monkeypatch.setattr(
        research_pipeline.client.responses,
        "parse",
        lambda **kwargs: response,
    )

    with pytest.raises(
        ValueError,
        match="structured research extraction",
    ):
        research_pipeline.research_company(
            source_material=source_material,
            config=product_config,
        )
