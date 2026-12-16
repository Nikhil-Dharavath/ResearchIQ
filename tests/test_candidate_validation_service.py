
import sqlite3
from types import SimpleNamespace

import pytest

from app.schemas.research import SemanticEntailmentResult
from app.services.candidate_validation_service import (
    validate_candidates_for_run,
)


class FakeResponses:
    def parse(self, **kwargs):
        return SimpleNamespace(
            output_parsed=SemanticEntailmentResult(
                verdict="supported",
                evidence_assessment="The source directly supports the finding.",
                reasoning="The quoted evidence establishes the stated project capacity.",
                limitations=[],
            ),
            usage=SimpleNamespace(
                input_tokens=100,
                output_tokens=30,
            ),
        )


class FakeClient:
    def __init__(self):
        self.responses = FakeResponses()


@pytest.fixture
def evaluator():
    return FakeClient()


@pytest.fixture
def db():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    connection.executescript("""
        CREATE TABLE research_runs (
            id INTEGER PRIMARY KEY
        );

        CREATE TABLE evidence_sources (
            id INTEGER PRIMARY KEY,
            run_id INTEGER NOT NULL,
            source_key TEXT NOT NULL,
            content TEXT NOT NULL,
            title TEXT,
            source_url TEXT
        );

        CREATE TABLE extraction_candidates (
            id INTEGER PRIMARY KEY,
            run_id INTEGER NOT NULL,
            source_key TEXT,
            source_id INTEGER,
            title TEXT NOT NULL,
            finding TEXT NOT NULL,
            evidence_quote TEXT NOT NULL
        );

                CREATE TABLE validation_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL,
            attempt_number INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'running'
                CHECK (status IN ('running', 'completed', 'failed')),
            model_name TEXT,
            prompt_version TEXT,
            started_at TEXT DEFAULT CURRENT_TIMESTAMP,
            completed_at TEXT,
            error_message TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (run_id, attempt_number),
            FOREIGN KEY (run_id)
                REFERENCES research_runs(id)
                ON DELETE CASCADE
        );

        CREATE TABLE candidate_validation_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            attempt_id INTEGER,
            validation_type TEXT NOT NULL,
            status TEXT NOT NULL,
            result_details_json TEXT,
            message TEXT,
            validated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (attempt_id)
                REFERENCES validation_attempts(id)
                ON DELETE CASCADE
        );
    """)

    connection.execute(
        "INSERT INTO research_runs (id) VALUES (1)"
    )

    connection.execute(
        """
        INSERT INTO evidence_sources (
            id, run_id, source_key, content, title, source_url
        )
        VALUES (
            1, 1, 'SRC-001',
            'The company completed 50 MW of solar projects.',
            'Project portfolio',
            'https://example.com/projects'
        )
        """
    )

    connection.execute(
        """
        INSERT INTO extraction_candidates (
            id, run_id, source_key, source_id,
            title, finding, evidence_quote
        )
        VALUES (
            1, 1, 'SRC-001', 1,
            'Solar project execution',
            'The company completed 50 MW of solar projects.',
            'The company completed 50 MW of solar projects.'
        )
        """
    )

    connection.commit()
    yield connection
    connection.close()


def validate(db, evaluator):
    return validate_candidates_for_run(
        db,
        1,
        evaluator_client=evaluator,
        evaluator_model="test-evaluator",
    )


def test_valid_candidate_results_are_persisted(db, evaluator):
    result = validate(db, evaluator)

    assert result["candidate_count"] == 1
    assert result["validation_count"] == 3
    assert result["passed"] == 3
    assert result["failed"] == 0
    assert result["inconclusive"] == 0
    assert result["skipped"] == 0
    assert result["semantic_evaluation_count"] == 1

    rows = db.execute(
        """
        SELECT validation_type, status
        FROM candidate_validation_results
        ORDER BY id
        """
    ).fetchall()

    assert len(rows) == 3
    assert [row["validation_type"] for row in rows] == [
        "source_attribution",
        "quote_authenticity",
        "semantic_entailment",
    ]


def test_mismatched_source_id_fails_attribution(db, evaluator):
    db.execute(
        "UPDATE extraction_candidates SET source_id = 999 WHERE id = 1"
    )
    db.commit()

    result = validate(db, evaluator)

    assert result["failed"] == 1
    assert result["skipped"] == 2
    assert result["semantic_evaluation_count"] == 0

    rows = db.execute(
        """
        SELECT validation_type, status
        FROM candidate_validation_results
        ORDER BY id
        """
    ).fetchall()

    assert rows[0]["status"] == "failed"
    assert rows[1]["status"] == "skipped"
    assert rows[2]["status"] == "skipped"


def test_missing_source_reference_is_preserved(db, evaluator):
    db.execute(
        """
        INSERT INTO extraction_candidates (
            id, run_id, source_key, source_id,
            title, finding, evidence_quote
        )
        VALUES (
            2, 1, NULL, NULL,
            'Unattributed finding',
            'Some unsupported finding.',
            'Some unsupported quotation.'
        )
        """
    )
    db.commit()

    result = validate(db, evaluator)

    assert result["candidate_count"] == 2
    assert result["semantic_evaluation_count"] == 1

    candidate = db.execute(
        "SELECT * FROM extraction_candidates WHERE id = 2"
    ).fetchone()

    assert candidate is not None
    assert candidate["source_id"] is None

    semantic_result = db.execute(
        """
        SELECT status
        FROM candidate_validation_results
        WHERE candidate_id = 2
          AND validation_type = 'semantic_entailment'
        """
    ).fetchone()

    assert semantic_result["status"] == "skipped"


def test_repeated_validation_preserves_audit_history(db, evaluator):
    validate(db, evaluator)
    validate(db, evaluator)

    count = db.execute(
        """
        SELECT COUNT(*)
        FROM candidate_validation_results
        WHERE candidate_id = 1
        """
    ).fetchone()[0]

    assert count == 6


def test_unknown_research_run_is_rejected(db, evaluator):
    with pytest.raises(ValueError):
        validate_candidates_for_run(
            db,
            999,
            evaluator_client=evaluator,
            evaluator_model="test-evaluator",
        )


def test_semantic_api_failure_does_not_persist_partial_results(db):
    class FailingResponses:
        def parse(self, **kwargs):
            raise TimeoutError("API timeout")

    failing_client = SimpleNamespace(
        responses=FailingResponses()
    )

    with pytest.raises(TimeoutError, match="API timeout"):
        validate_candidates_for_run(
            db,
            1,
            evaluator_client=failing_client,
            evaluator_model="test-evaluator",
        )

    count = db.execute(
        "SELECT COUNT(*) FROM candidate_validation_results"
    ).fetchone()[0]

    assert count == 0

    attempt = db.execute(
        "SELECT status, error_message FROM validation_attempts"
    ).fetchone()

    assert attempt["status"] == "failed"
    assert "API timeout" in attempt["error_message"]

def test_successful_validation_creates_completed_attempt(db, evaluator):
    result = validate(db, evaluator)

    assert result["attempt_id"] is not None
    assert result["attempt_number"] == 1
    assert result["attempt_status"] == "completed"

    attempt = db.execute(
        "SELECT * FROM validation_attempts WHERE id = ?",
        (result["attempt_id"],),
    ).fetchone()

    assert attempt["status"] == "completed"
    assert attempt["model_name"] == "test-evaluator"

    linked_results = db.execute(
        """
        SELECT COUNT(*)
        FROM candidate_validation_results
        WHERE attempt_id = ?
        """,
        (result["attempt_id"],),
    ).fetchone()[0]

    assert linked_results == 3


def test_repeated_validation_creates_separate_attempts(db, evaluator):
    first = validate(db, evaluator)
    second = validate(db, evaluator)

    assert first["attempt_number"] == 1
    assert second["attempt_number"] == 2
    assert first["attempt_id"] != second["attempt_id"]

    attempts = db.execute(
        """
        SELECT status, attempt_number
        FROM validation_attempts
        ORDER BY attempt_number
        """
    ).fetchall()

    assert len(attempts) == 2
    assert [row["status"] for row in attempts] == [
        "completed",
        "completed",
    ]

    for attempt_id in (first["attempt_id"], second["attempt_id"]):
        count = db.execute(
            """
            SELECT COUNT(*)
            FROM candidate_validation_results
            WHERE attempt_id = ?
            """,
            (attempt_id,),
        ).fetchone()[0]

        assert count == 3




def test_validation_continues_after_individual_candidate_failures(
    db, evaluator
):
    # Candidate 2: unknown source, so attribution fails.
    db.execute(
        """
        INSERT INTO extraction_candidates (
            id, run_id, source_key, source_id,
            title, finding, evidence_quote
        )
        VALUES (
            2, 1, 'SRC-UNKNOWN', NULL,
            'Unattributed finding',
            'Unsupported claim.',
            'Unsupported quotation.'
        )
        """
    )

    # Candidate 3: valid source but incorrect quotation.
    db.execute(
        """
        INSERT INTO extraction_candidates (
            id, run_id, source_key, source_id,
            title, finding, evidence_quote
        )
        VALUES (
            3, 1, 'SRC-001', 1,
            'Incorrect quotation',
            'The company completed 70 MW of projects.',
            'The company completed 70 MW of projects.'
        )
        """
    )

    # Candidate 4: valid source and quotation.
    db.execute(
        """
        INSERT INTO extraction_candidates (
            id, run_id, source_key, source_id,
            title, finding, evidence_quote
        )
        VALUES (
            4, 1, 'SRC-001', 1,
            'Another valid finding',
            'The company completed 50 MW of solar projects.',
            'The company completed 50 MW of solar projects.'
        )
        """
    )

    db.commit()

    result = validate(db, evaluator)

    assert result["candidate_count"] == 4
    assert result["attempt_status"] == "completed"
    assert result["semantic_evaluation_count"] == 2

    rows = db.execute(
        """
        SELECT
            candidate_id,
            validation_type,
            status
        FROM candidate_validation_results
        ORDER BY candidate_id, validation_type
        """
    ).fetchall()

    results_by_candidate = {}

    for row in rows:
        results_by_candidate.setdefault(
            row["candidate_id"], {}
        )[row["validation_type"]] = row["status"]

    assert len(results_by_candidate) == 4

    assert results_by_candidate[1]["semantic_entailment"] == "passed"

    assert results_by_candidate[2]["source_attribution"] == "failed"
    assert results_by_candidate[2]["quote_authenticity"] == "skipped"
    assert results_by_candidate[2]["semantic_entailment"] == "skipped"

    assert results_by_candidate[3]["source_attribution"] == "passed"
    assert results_by_candidate[3]["quote_authenticity"] == "failed"
    assert results_by_candidate[3]["semantic_entailment"] == "skipped"

    assert results_by_candidate[4]["semantic_entailment"] == "passed"




def test_semantic_failure_does_not_interrupt_other_candidates(db):
    class SelectiveResponses:
        def parse(self, **kwargs):
            prompt_text = str(kwargs.get("input", ""))

            if "70 MW" in prompt_text:
                verdict = "contradicted"
                reasoning = "The source does not support this capacity."
            else:
                verdict = "supported"
                reasoning = "The source supports this finding."

            return SimpleNamespace(
                output_parsed=SemanticEntailmentResult(
                    verdict=verdict,
                    evidence_assessment="Evidence evaluated.",
                    reasoning=reasoning,
                    limitations=[],
                ),
                usage=SimpleNamespace(
                    input_tokens=100,
                    output_tokens=30,
                ),
            )

    selective_client = SimpleNamespace(
        responses=SelectiveResponses()
    )

    db.execute(
        """
        INSERT INTO extraction_candidates (
            id, run_id, source_key, source_id,
            title, finding, evidence_quote
        )
        VALUES (
            2, 1, 'SRC-001', 1,
            'Contradicted finding',
            'The company completed 70 MW of solar projects.',
            'The company completed 50 MW of solar projects.'
        )
        """
    )
    db.commit()

    result = validate_candidates_for_run(
        db,
        1,
        evaluator_client=selective_client,
        evaluator_model="test-evaluator",
    )

    assert result["candidate_count"] == 2
    assert result["attempt_status"] == "completed"
    assert result["semantic_evaluation_count"] == 2

    rows = db.execute(
        """
        SELECT candidate_id, status
        FROM candidate_validation_results
        WHERE validation_type = 'semantic_entailment'
        ORDER BY candidate_id
        """
    ).fetchall()

    assert rows[0]["status"] == "passed"
    assert rows[1]["status"] == "failed"



def test_retry_succeeds_after_operational_failure(db, evaluator):
    class FailingResponses:
        def parse(self, **kwargs):
            raise TimeoutError("API timeout")

    failing_client = SimpleNamespace(
        responses=FailingResponses()
    )

    # First attempt: simulate API failure.
    with pytest.raises(TimeoutError, match="API timeout"):
        validate_candidates_for_run(
            db,
            1,
            evaluator_client=failing_client,
            evaluator_model="test-evaluator",
        )

    # Second attempt: retry with a working evaluator.
    retry_result = validate(db, evaluator)

    assert retry_result["attempt_number"] == 2
    assert retry_result["attempt_status"] == "completed"
    assert retry_result["candidate_count"] == 1
    assert retry_result["validation_count"] == 3

    attempts = db.execute(
        """
        SELECT attempt_number, status, error_message
        FROM validation_attempts
        ORDER BY attempt_number
        """
    ).fetchall()

    assert len(attempts) == 2

    assert attempts[0]["attempt_number"] == 1
    assert attempts[0]["status"] == "failed"
    assert "API timeout" in attempts[0]["error_message"]

    assert attempts[1]["attempt_number"] == 2
    assert attempts[1]["status"] == "completed"
    assert attempts[1]["error_message"] is None

    # Only the successful retry should have validation results.
    results = db.execute(
        """
        SELECT attempt_id, COUNT(*) AS result_count
        FROM candidate_validation_results
        GROUP BY attempt_id
        """
    ).fetchall()

    assert len(results) == 1
    assert results[0]["attempt_id"] == retry_result["attempt_id"]
    assert results[0]["result_count"] == 3




def test_retry_revalidates_all_candidates_after_failed_attempt(
    db, evaluator
):
    # Add a second valid candidate.
    db.execute(
        """
        INSERT INTO extraction_candidates (
            id, run_id, source_key, source_id,
            title, finding, evidence_quote
        )
        VALUES (
            2, 1, 'SRC-001', 1,
            'Solar project portfolio',
            'The company completed 50 MW of solar projects.',
            'The company completed 50 MW of solar projects.'
        )
        """
    )
    db.commit()

    class FailingResponses:
        def parse(self, **kwargs):
            raise TimeoutError("API timeout")

    failing_client = SimpleNamespace(
        responses=FailingResponses()
    )

    # Attempt 1 fails during the first semantic evaluation.
    with pytest.raises(TimeoutError, match="API timeout"):
        validate_candidates_for_run(
            db,
            1,
            evaluator_client=failing_client,
            evaluator_model="test-evaluator",
        )

    # Attempt 2 retries using the working evaluator.
    result = validate(db, evaluator)

    assert result["attempt_number"] == 2
    assert result["attempt_status"] == "completed"
    assert result["candidate_count"] == 2
    assert result["validation_count"] == 6
    assert result["semantic_evaluation_count"] == 2

    # Both candidates must have all three results
    # associated with the successful retry.
    rows = db.execute(
        """
        SELECT
            candidate_id,
            attempt_id,
            COUNT(*) AS result_count
        FROM candidate_validation_results
        GROUP BY candidate_id, attempt_id
        ORDER BY candidate_id
        """
    ).fetchall()

    assert len(rows) == 2

    for row in rows:
        assert row["attempt_id"] == result["attempt_id"]
        assert row["result_count"] == 3

    # Failed attempt must have no persisted validation results.
    failed_attempt_results = db.execute(
        """
        SELECT COUNT(*)
        FROM candidate_validation_results vr
        JOIN validation_attempts va
            ON va.id = vr.attempt_id
        WHERE va.attempt_number = 1
        """
    ).fetchone()[0]

    assert failed_attempt_results == 0
