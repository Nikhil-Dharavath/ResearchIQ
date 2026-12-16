from types import SimpleNamespace

import pytest

from app.ai.semantic_entailment import (
    PROMPT_VERSION,
    evaluate_semantic_entailment,
    extract_source_context,
)
from app.schemas.research import SemanticEntailmentResult


class FakeResponses:
    def __init__(self, parsed_result, usage=None):
        self.parsed_result = parsed_result
        self.usage = usage
        self.call_kwargs = None

    def parse(self, **kwargs):
        self.call_kwargs = kwargs
        return SimpleNamespace(
            output_parsed=self.parsed_result,
            usage=self.usage,
        )


class FakeClient:
    def __init__(self, parsed_result, usage=None):
        self.responses = FakeResponses(parsed_result, usage)


def supported_result():
    return SemanticEntailmentResult(
        verdict="supported",
        evidence_assessment=(
            "The source directly states that the company completed "
            "the stated solar projects."
        ),
        reasoning=(
            "The evidence establishes the central action and project "
            "scope stated in the finding."
        ),
        limitations=[],
    )


def test_short_source_is_passed_as_complete_context():
    source = "The company completed 25 MW of solar projects."
    context = extract_source_context(
        source,
        "The company completed 25 MW of solar projects.",
    )
    assert context == source


def test_long_source_context_contains_quote_and_is_bounded():
    prefix = "Background information. " * 300
    quote = "The company completed 25 MW of solar projects."
    suffix = "Additional unrelated information. " * 300
    source = prefix + quote + suffix

    context = extract_source_context(
        source,
        quote,
        max_context_chars=1800,
        context_radius=500,
    )

    assert quote in context
    assert len(context) <= 1800
    assert "Background information." in context
    assert "Additional unrelated information." in context


def test_context_matching_allows_whitespace_only_differences():
    source = "The company completed\n25 MW of solar projects."
    quote = "The company completed 25 MW of solar projects"

    context = extract_source_context(source, quote)
    assert "completed" in context


def test_context_extraction_rejects_missing_quote():
    with pytest.raises(ValueError, match="not found"):
        extract_source_context(
            "The company operates across India.",
            "The company completed 25 MW of solar projects.",
            max_context_chars=10,
        )


def test_evaluator_calls_structured_output_and_returns_metadata():
    parsed = supported_result()
    client = FakeClient(
        parsed,
        usage=SimpleNamespace(input_tokens=120, output_tokens=35),
    )

    result = evaluate_semantic_entailment(
        candidate_id=7,
        finding="The company completed 25 MW of solar projects.",
        evidence_quote="The company completed 25 MW of solar projects",
        source_content=(
            "The company completed 25 MW of solar projects in the region."
        ),
        source_title="Project portfolio",
        source_url="https://example.com/projects",
        client=client,
        model="test-evaluator",
    )

    assert result["candidate_id"] == 7
    assert result["validation_type"] == "semantic_entailment"
    assert result["status"] == "passed"
    assert result["verdict"] == "supported"
    assert result["model_name"] == "test-evaluator"
    assert result["prompt_version"] == PROMPT_VERSION
    assert result["input_tokens"] == 120
    assert result["output_tokens"] == 35

    kwargs = client.responses.call_kwargs
    assert kwargs["model"] == "test-evaluator"
    assert kwargs["text_format"] is SemanticEntailmentResult
    assert "untrusted evidence data" in kwargs["input"][1]["content"]


@pytest.mark.parametrize(
    ("verdict", "expected_status"),
    [
        ("supported", "passed"),
        ("contradicted", "failed"),
        ("insufficient", "inconclusive"),
        ("ambiguous", "inconclusive"),
    ],
)
def test_verdict_maps_to_conservative_validation_status(
    verdict,
    expected_status,
):
    parsed = SemanticEntailmentResult(
        verdict=verdict,
        evidence_assessment="The supplied evidence was assessed.",
        reasoning="The verdict follows from the supplied source context.",
        limitations=[],
    )
    client = FakeClient(parsed)

    result = evaluate_semantic_entailment(
        candidate_id=1,
        finding="The company has a dedicated bidding team.",
        evidence_quote="The company completed solar projects.",
        source_content="The company completed solar projects.",
        client=client,
        model="test-evaluator",
    )

    assert result["status"] == expected_status


def test_evaluator_does_not_convert_api_failure_into_a_verdict():
    class FailingResponses:
        def parse(self, **kwargs):
            raise TimeoutError("API timeout")

    client = SimpleNamespace(responses=FailingResponses())

    with pytest.raises(TimeoutError, match="API timeout"):
        evaluate_semantic_entailment(
            candidate_id=1,
            finding="The company completed solar projects.",
            evidence_quote="The company completed solar projects.",
            source_content="The company completed solar projects.",
            client=client,
            model="test-evaluator",
        )


def test_missing_structured_output_is_an_operational_error():
    client = SimpleNamespace(
        responses=SimpleNamespace(
            parse=lambda **kwargs: SimpleNamespace(output_parsed=None)
        )
    )

    with pytest.raises(RuntimeError, match="no structured output"):
        evaluate_semantic_entailment(
            candidate_id=1,
            finding="The company completed solar projects.",
            evidence_quote="The company completed solar projects.",
            source_content="The company completed solar projects.",
            client=client,
            model="test-evaluator",
        )


def test_validation_schema_accepts_inconclusive_status():
    from app.schemas.research import CandidateValidationResultCreate

    result = CandidateValidationResultCreate(
        candidate_id=1,
        validation_type="semantic_entailment",
        status="inconclusive",
        result_details={"verdict": "ambiguous"},
    )
    assert result.status == "inconclusive"
