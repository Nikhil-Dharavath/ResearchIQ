
from types import SimpleNamespace

from app.ai.candidate_validation import (
    validate_candidate_provenance,
)


def make_candidate(source_key, quote):
    return SimpleNamespace(
        source_key=source_key,
        evidence_quote=quote,
    )


def test_valid_source_and_quote_pass():
    candidate = make_candidate(
        "SRC-001",
        "The company completed 50 MW of solar projects.",
    )

    sources = {
        "SRC-001": "The company completed 50 MW of solar projects."
    }

    results = validate_candidate_provenance(candidate, sources)

    assert results[0]["status"] == "passed"
    assert results[1]["status"] == "passed"


def test_unknown_source_fails_attribution():
    candidate = make_candidate(
        "SRC-999",
        "The company completed 50 MW of solar projects.",
    )

    sources = {
        "SRC-001": "The company completed 50 MW of solar projects."
    }

    results = validate_candidate_provenance(candidate, sources)

    assert results[0]["status"] == "failed"
    assert results[1]["status"] == "skipped"


def test_missing_source_key_fails_attribution():
    candidate = make_candidate(
        None,
        "The company completed 50 MW of solar projects.",
    )

    results = validate_candidate_provenance(candidate, {})

    assert results[0]["status"] == "failed"
    assert results[1]["status"] == "skipped"


def test_quote_from_another_source_fails():
    candidate = make_candidate(
        "SRC-002",
        "The company completed 50 MW of solar projects.",
    )

    sources = {
        "SRC-001": "The company completed 50 MW of solar projects.",
        "SRC-002": "The company operates across India.",
    }

    results = validate_candidate_provenance(candidate, sources)

    assert results[0]["status"] == "passed"
    assert results[1]["status"] == "failed"


def test_whitespace_differences_are_allowed():
    candidate = make_candidate(
        "SRC-001",
        "The company completed\n50 MW of solar projects.",
    )

    sources = {
        "SRC-001": "The company completed 50 MW of solar projects."
    }

    results = validate_candidate_provenance(candidate, sources)

    assert results[0]["status"] == "passed"
    assert results[1]["status"] == "passed"




def test_missing_source_content_skips_quote_validation():
    candidate = make_candidate(
        "SRC-001",
        "The company completed 50 MW of solar projects.",
    )

    sources = {
        "SRC-001": None,
    }

    results = validate_candidate_provenance(candidate, sources)

    assert results[0]["status"] == "passed"
    assert results[1]["status"] == "skipped"


def test_invalid_quote_value_fails_safely():
    candidate = make_candidate(
        "SRC-001",
        None,
    )

    sources = {
        "SRC-001": "The company completed 50 MW of solar projects."
    }

    results = validate_candidate_provenance(candidate, sources)

    assert results[0]["status"] == "passed"
    assert results[1]["status"] == "failed"


def test_modified_words_or_punctuation_fail():
    candidate = make_candidate(
        "SRC-001",
        "The company completed 50 MW of solar project!",
    )

    sources = {
        "SRC-001": "The company completed 50 MW of solar projects."
    }

    results = validate_candidate_provenance(candidate, sources)

    assert results[0]["status"] == "passed"
    assert results[1]["status"] == "failed"
