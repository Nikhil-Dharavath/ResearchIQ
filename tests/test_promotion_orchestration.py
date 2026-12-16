
import sqlite3

import pytest

from app.services.promotion_service import (
    promote_eligible_candidates_for_run,
)


@pytest.fixture
def connection():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    conn.executescript("""
        CREATE TABLE research_runs (
            id INTEGER PRIMARY KEY
        );

        CREATE TABLE evidence_sources (
            id INTEGER PRIMARY KEY,
            run_id INTEGER NOT NULL,
            source_key TEXT NOT NULL,
            content TEXT,
            UNIQUE(id, run_id),
            FOREIGN KEY (run_id) REFERENCES research_runs(id)
        );

        CREATE TABLE research_findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL,
            source_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            finding TEXT NOT NULL,
            evidence_quote TEXT NOT NULL,
            confidence TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            FOREIGN KEY (source_id, run_id)
                REFERENCES evidence_sources(id, run_id)
        );

        CREATE TABLE extraction_candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL,
            source_key TEXT,
            source_id INTEGER,
            title TEXT NOT NULL,
            finding TEXT NOT NULL,
            evidence_quote TEXT NOT NULL,
            confidence TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            promoted_finding_id INTEGER UNIQUE,
            FOREIGN KEY (run_id) REFERENCES research_runs(id),
            FOREIGN KEY (source_id, run_id)
                REFERENCES evidence_sources(id, run_id),
            FOREIGN KEY (promoted_finding_id)
                REFERENCES research_findings(id)
        );

        CREATE TABLE candidate_criterion_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            criterion TEXT NOT NULL,
            evidence_direction TEXT NOT NULL,
            FOREIGN KEY (candidate_id)
                REFERENCES extraction_candidates(id)
        );

        CREATE TABLE finding_criterion_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            finding_id INTEGER NOT NULL,
            criterion TEXT NOT NULL,
            evidence_direction TEXT NOT NULL,
            FOREIGN KEY (finding_id)
                REFERENCES research_findings(id)
        );

        CREATE TABLE candidate_research_dimension_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            dimension_id TEXT NOT NULL,
            UNIQUE (candidate_id, dimension_id),
            FOREIGN KEY (candidate_id)
                REFERENCES extraction_candidates(id)
                ON DELETE CASCADE
        );

        CREATE TABLE finding_research_dimension_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            finding_id INTEGER NOT NULL,
            dimension_id TEXT NOT NULL,
            UNIQUE (finding_id, dimension_id),
            FOREIGN KEY (finding_id)
                REFERENCES research_findings(id)
                ON DELETE CASCADE
        );

        CREATE TABLE validation_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL,
            attempt_number INTEGER NOT NULL,
            status TEXT NOT NULL
                CHECK (status IN ('running', 'completed', 'failed')),
            model_name TEXT,
            prompt_version TEXT,
            started_at TEXT,
            completed_at TEXT,
            error_message TEXT,
            UNIQUE (run_id, attempt_number),
            FOREIGN KEY (run_id)
                REFERENCES research_runs(id)
        );

        CREATE TABLE candidate_validation_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            attempt_id INTEGER,
            validation_type TEXT NOT NULL,
            status TEXT NOT NULL,
            result_details_json TEXT,
            message TEXT,
            FOREIGN KEY (candidate_id)
                REFERENCES extraction_candidates(id),
            FOREIGN KEY (attempt_id)
                REFERENCES validation_attempts(id)
        );
    """)

    conn.execute("INSERT INTO research_runs (id) VALUES (1)")

    conn.execute("""
        INSERT INTO evidence_sources (id, run_id, source_key, content)
        VALUES (1, 1, 'source_1', 'Example source content')
    """)

    conn.commit()

    yield conn
    conn.close()


def add_candidate(
    connection,
    *,
    title,
    validation_statuses=None,
    already_promoted=False,
    attempt_id=None,
):
    cursor = connection.execute("""
        INSERT INTO extraction_candidates (
            run_id,
            source_key,
            source_id,
            title,
            finding,
            evidence_quote,
            confidence,
            status
        )
        VALUES (1, 'source_1', 1, ?, ?, ?, 'high', 'pending')
    """, (
        title,
        f"{title} finding",
        f"{title} evidence quote",
    ))

    candidate_id = cursor.lastrowid

    if validation_statuses is not None:
        # Reuse a shared run-level attempt when supplied.
        # Otherwise, create an independent attempt for this candidate.
        if attempt_id is None:
            attempt_number = connection.execute(
                """
                SELECT COALESCE(MAX(attempt_number), 0) + 1
                FROM validation_attempts
                WHERE run_id = 1
                """
            ).fetchone()[0]

            attempt_cursor = connection.execute(
                """
                INSERT INTO validation_attempts (
                    run_id,
                    attempt_number,
                    status,
                    model_name,
                    prompt_version
                )
                VALUES (1, ?, 'completed', 'test-model', 'test-v1')
                """,
                (attempt_number,),
            )

            attempt_id = attempt_cursor.lastrowid

        # Associate this candidate's results with the selected attempt.
        for validation_type, status in validation_statuses.items():
            connection.execute(
                """
                INSERT INTO candidate_validation_results (
                    candidate_id,
                    attempt_id,
                    validation_type,
                    status
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    candidate_id,
                    attempt_id,
                    validation_type,
                    status,
                ),
            )

    if already_promoted:
        finding_cursor = connection.execute("""
            INSERT INTO research_findings (
                run_id,
                source_id,
                title,
                finding,
                evidence_quote,
                confidence,
                status
            )
            VALUES (
                1, 1, ?, ?, ?, 'high', 'pending'
            )
        """, (
            title,
            f"{title} finding",
            f"{title} evidence quote",
        ))

        connection.execute("""
            UPDATE extraction_candidates
            SET status = 'promoted',
                promoted_finding_id = ?
            WHERE id = ?
        """, (
            finding_cursor.lastrowid,
            candidate_id,
        ))

    connection.commit()
    return candidate_id


def all_passed():
    return {
        "source_attribution": "passed",
        "quote_authenticity": "passed",
        "semantic_entailment": "passed",
    }


def test_coordinator_processes_mixed_candidate_outcomes(connection):
    # One completed validation attempt represents the entire run.
    attempt_cursor = connection.execute(
        """
        INSERT INTO validation_attempts (
            run_id,
            attempt_number,
            status,
            model_name,
            prompt_version
        )
        VALUES (1, 1, 'completed', 'test-model', 'test-v1')
        """
    )

    shared_attempt_id = attempt_cursor.lastrowid

    # A: eligible for promotion
    add_candidate(
        connection,
        title="Candidate A",
        validation_statuses=all_passed(),
        attempt_id=shared_attempt_id,
    )

    # B: failed validation
    failed = all_passed()
    failed["semantic_entailment"] = "failed"

    add_candidate(
        connection,
        title="Candidate B",
        validation_statuses=failed,
        attempt_id=shared_attempt_id,
    )

    # C: inconclusive validation
    inconclusive = all_passed()
    inconclusive["semantic_entailment"] = "inconclusive"

    add_candidate(
        connection,
        title="Candidate C",
        validation_statuses=inconclusive,
        attempt_id=shared_attempt_id,
    )

    # D: missing validation result
    incomplete = all_passed()
    del incomplete["semantic_entailment"]

    add_candidate(
        connection,
        title="Candidate D",
        validation_statuses=incomplete,
        attempt_id=shared_attempt_id,
    )

    # E: already promoted
    add_candidate(
        connection,
        title="Candidate E",
        validation_statuses=all_passed(),
        already_promoted=True,
        attempt_id=shared_attempt_id,
    )

    # Verify that all candidates share one validation attempt.
    attempt_count = connection.execute(
        "SELECT COUNT(*) FROM validation_attempts"
    ).fetchone()[0]

    assert attempt_count == 1

    # Four candidates have three results; D has two.
    validation_result_count = connection.execute(
        "SELECT COUNT(*) FROM candidate_validation_results"
    ).fetchone()[0]

    assert validation_result_count == 14

    result = promote_eligible_candidates_for_run(
        connection,
        run_id=1,
    )

    assert result["candidate_count"] == 5
    assert result["promoted"] == 1
    assert result["rejected"] == 1
    assert result["human_review_required"] == 1
    assert result["validation_incomplete"] == 1
    assert result["already_promoted"] == 1

    assert len(result["results"]) == 5

    # Only A and E should have research findings.
    finding_count = connection.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0]

    assert finding_count == 2


def test_coordinator_handles_run_with_no_candidates(connection):
    result = promote_eligible_candidates_for_run(
        connection,
        run_id=1,
    )

    assert result["candidate_count"] == 0
    assert result["promoted"] == 0
    assert result["rejected"] == 0
    assert result["human_review_required"] == 0
    assert result["validation_incomplete"] == 0
    assert result["already_promoted"] == 0
    assert result["results"] == []


def test_coordinator_rejects_unknown_run(connection):
    with pytest.raises(ValueError, match="Research run 999 was not found"):
        promote_eligible_candidates_for_run(
            connection,
            run_id=999,
        )
