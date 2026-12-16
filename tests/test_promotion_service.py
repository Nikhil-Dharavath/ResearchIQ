
import sqlite3

import pytest

from app.services.promotion_service import promote_candidate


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
            UNIQUE (id, run_id)
        );

        CREATE TABLE research_findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL,
            source_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            finding TEXT NOT NULL,
            evidence_quote TEXT NOT NULL,
            confidence TEXT NOT NULL DEFAULT 'medium'
                CHECK (confidence IN ('low', 'medium', 'high')),
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'accepted', 'rejected')),
            FOREIGN KEY (run_id)
                REFERENCES research_runs(id),
            FOREIGN KEY (source_id, run_id)
                REFERENCES evidence_sources(id, run_id)
        );

        CREATE TABLE extraction_candidates (
            id INTEGER PRIMARY KEY,
            run_id INTEGER NOT NULL,
            source_id INTEGER,
            title TEXT NOT NULL,
            finding TEXT NOT NULL,
            evidence_quote TEXT NOT NULL,
            confidence TEXT NOT NULL DEFAULT 'medium',
            status TEXT NOT NULL DEFAULT 'pending',
            promoted_finding_id INTEGER UNIQUE,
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
            UNIQUE (candidate_id, criterion)
        );

        CREATE TABLE finding_criterion_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            finding_id INTEGER NOT NULL,
            criterion TEXT NOT NULL,
            evidence_direction TEXT NOT NULL,
            UNIQUE (finding_id, criterion),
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
            FOREIGN KEY (attempt_id)
                REFERENCES validation_attempts(id)
        );
    """)

    connection.execute(
        "INSERT INTO research_runs (id) VALUES (1)"
    )

    connection.execute(
        """
        INSERT INTO evidence_sources (
            id, run_id, source_key, content
        )
        VALUES (
            1, 1, 'SRC-001',
            'The company completed 50 MW of solar projects.'
        )
        """
    )

    connection.execute(
        """
        INSERT INTO extraction_candidates (
            id, run_id, source_id, title,
            finding, evidence_quote, confidence
        )
        VALUES (
            1, 1, 1,
            'Solar project execution',
            'The company completed 50 MW of solar projects.',
            'The company completed 50 MW of solar projects.',
            'high'
        )
        """
    )

    connection.executemany(
        """
        INSERT INTO candidate_criterion_mappings (
            candidate_id, criterion, evidence_direction
        )
        VALUES (?, ?, ?)
        """,
        [
            (1, "solar_epc_fit", "supports"),
            (1, "tender_activity", "contradicts"),
        ],
    )

    connection.executemany(
        """
        INSERT INTO candidate_research_dimension_mappings (
            candidate_id, dimension_id
        )
        VALUES (?, ?)
        """,
        [
            (1, "products"),
            (1, "technical_capabilities"),
        ],
    )

    connection.execute(
        """
        INSERT INTO validation_attempts (
            id, run_id, attempt_number, status,
            model_name, prompt_version
        )
        VALUES (1, 1, 1, 'completed', 'test-model', 'test-v1')
        """
    )

    connection.executemany(
        """
        INSERT INTO candidate_validation_results (
            candidate_id, attempt_id,validation_type, status
        )
        VALUES (?, ?, ?, ?)
        """,
        [
            (1, 1, "source_attribution", "passed"),
            (1, 1, "quote_authenticity", "passed"),
            (1, 1, "semantic_entailment", "passed"),
        ],
    )

    connection.commit()
    yield connection
    connection.close()


def test_valid_candidate_is_promoted(db):
    result = promote_candidate(db, 1)

    assert result["promoted"] is True
    assert result["status"] == "promoted"

    finding = db.execute(
        "SELECT * FROM research_findings WHERE id = ?",
        (result["finding_id"],),
    ).fetchone()

    assert finding["title"] == "Solar project execution"
    assert finding["confidence"] == "high"
    assert finding["status"] == "pending"


def test_criterion_mappings_are_transferred(db):
    result = promote_candidate(db, 1)

    mappings = db.execute(
        """
        SELECT criterion, evidence_direction
        FROM finding_criterion_mappings
        WHERE finding_id = ?
        ORDER BY criterion
        """,
        (result["finding_id"],),
    ).fetchall()

    assert len(mappings) == 2
    assert mappings[0]["criterion"] == "solar_epc_fit"
    assert mappings[0]["evidence_direction"] == "supports"
    assert mappings[1]["criterion"] == "tender_activity"
    assert mappings[1]["evidence_direction"] == "contradicts"


def test_candidate_is_linked_to_promoted_finding(db):
    result = promote_candidate(db, 1)

    candidate = db.execute(
        "SELECT status, promoted_finding_id FROM extraction_candidates WHERE id = 1"
    ).fetchone()

    assert candidate["status"] == "promoted"
    assert candidate["promoted_finding_id"] == result["finding_id"]


def test_repeated_promotion_does_not_create_duplicate(db):
    first = promote_candidate(db, 1)
    second = promote_candidate(db, 1)

    assert first["promoted"] is True
    assert second["promoted"] is False
    assert second["status"] == "already_promoted"
    assert first["finding_id"] == second["finding_id"]

    count = db.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0]

    assert count == 1


def test_missing_validation_prevents_promotion(db):
    db.execute(
        """
        DELETE FROM candidate_validation_results
        WHERE validation_type = 'semantic_entailment'
        """
    )
    db.commit()

    result = promote_candidate(db, 1)

    assert result["promoted"] is False
    assert result["status"] == "validation_incomplete"
    assert "semantic_entailment" in result["missing_validations"]

    count = db.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0]

    assert count == 0


def test_failed_validation_rejects_candidate(db):
    db.execute(
        """
        UPDATE candidate_validation_results
        SET status = 'failed'
        WHERE validation_type = 'semantic_entailment'
        """
    )
    db.commit()

    result = promote_candidate(db, 1)

    assert result["promoted"] is False
    assert result["status"] == "rejected"

    candidate = db.execute(
        "SELECT status FROM extraction_candidates WHERE id = 1"
    ).fetchone()

    assert candidate["status"] == "rejected"


def test_inconclusive_validation_requires_human_review(db):
    db.execute(
        """
        UPDATE candidate_validation_results
        SET status = 'inconclusive'
        WHERE validation_type = 'semantic_entailment'
        """
    )
    db.commit()

    result = promote_candidate(db, 1)

    assert result["promoted"] is False
    assert result["status"] == "human_review_required"


def test_skipped_validation_prevents_promotion(db):
    db.execute(
        """
        UPDATE candidate_validation_results
        SET status = 'skipped'
        WHERE validation_type = 'semantic_entailment'
        """
    )
    db.commit()

    result = promote_candidate(db, 1)

    assert result["promoted"] is False
    assert result["status"] == "validation_incomplete"


def test_candidate_without_criterion_mappings_can_be_promoted(db):
    db.execute(
        "DELETE FROM candidate_criterion_mappings WHERE candidate_id = 1"
    )
    db.commit()

    result = promote_candidate(db, 1)

    assert result["promoted"] is True

    count = db.execute(
        """
        SELECT COUNT(*)
        FROM finding_criterion_mappings
        WHERE finding_id = ?
        """,
        (result["finding_id"],),
    ).fetchone()[0]

    assert count == 0


def test_unknown_candidate_is_rejected(db):
    with pytest.raises(ValueError, match="not found"):
        promote_candidate(db, 999)


def test_invalid_source_rolls_back_promotion(db):
    # Disable FK checks temporarily to simulate inconsistent legacy data.
    db.execute("PRAGMA foreign_keys = OFF")

    db.execute(
        "UPDATE extraction_candidates SET source_id = 999 WHERE id = 1"
    )
    db.commit()

    db.execute("PRAGMA foreign_keys = ON")

    with pytest.raises(sqlite3.IntegrityError):
        promote_candidate(db, 1)

    count = db.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0]

    assert count == 0

    candidate = db.execute(
        "SELECT status, promoted_finding_id FROM extraction_candidates WHERE id = 1"
    ).fetchone()

    assert candidate["status"] == "pending"
    assert candidate["promoted_finding_id"] is None


def test_validations_from_different_attempts_cannot_be_combined(db):
    # Create a second completed attempt.
    db.execute(
        """
        INSERT INTO validation_attempts (
            id, run_id, attempt_number, status
        )
        VALUES (2, 1, 2, 'completed')
        """
    )

    # Remove semantic validation from Attempt 1.
    db.execute(
        """
        DELETE FROM candidate_validation_results
        WHERE candidate_id = 1
        AND attempt_id = 1
        AND validation_type = 'semantic_entailment'
        """
    )

    # Add semantic validation under Attempt 2.
    db.execute(
        """
        INSERT INTO candidate_validation_results (
            candidate_id, attempt_id, validation_type, status
        )
        VALUES (1, 2, 'semantic_entailment', 'passed')
        """
    )

    db.commit()

    result = promote_candidate(db, 1)

    assert result["promoted"] is False
    assert result["status"] == "validation_incomplete"

    count = db.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0]

    assert count == 0

def test_failed_attempt_cannot_promote_candidate(db):
    # Mark the existing attempt as failed.
    db.execute(
        """
        UPDATE validation_attempts
        SET status = 'failed'
        WHERE id = 1
        """
    )

    db.commit()

    result = promote_candidate(db, 1)

    assert result["promoted"] is False
    assert result["status"] == "validation_incomplete"

    count = db.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0]

    assert count == 0


def test_successful_retry_allows_promotion(db):
    # Mark Attempt 1 as failed.
    db.execute(
        """
        UPDATE validation_attempts
        SET status = 'failed'
        WHERE id = 1
        """
    )

    # Create a second completed attempt.
    db.execute(
        """
        INSERT INTO validation_attempts (
            id, run_id, attempt_number, status
        )
        VALUES (2, 1, 2, 'completed')
        """
    )

    # Record all three successful validations in Attempt 2.
    db.executemany(
        """
        INSERT INTO candidate_validation_results (
            candidate_id, attempt_id, validation_type, status
        )
        VALUES (?, ?, ?, ?)
        """,
        [
            (1, 2, "source_attribution", "passed"),
            (1, 2, "quote_authenticity", "passed"),
            (1, 2, "semantic_entailment", "passed"),
        ],
    )

    db.commit()

    result = promote_candidate(db, 1)

    assert result["promoted"] is True
    assert result["status"] == "promoted"




def test_latest_completed_attempt_is_authoritative(db):
    # Attempt 1 has all three successful validation results.
    # Create a newer completed attempt with no results for this candidate.
    db.execute(
        """
        INSERT INTO validation_attempts (
            id, run_id, attempt_number, status
        )
        VALUES (2, 1, 2, 'completed')
        """
    )
    db.commit()

    result = promote_candidate(db, 1)

    assert result["promoted"] is False
    assert result["status"] == "validation_incomplete"

    assert len(result["missing_validations"]) == 3

    count = db.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0]

    assert count == 0

def test_research_dimensions_are_transferred(db):
    result = promote_candidate(db, 1)

    mappings = db.execute(
        """
        SELECT dimension_id
        FROM finding_research_dimension_mappings
        WHERE finding_id = ?
        ORDER BY dimension_id
        """,
        (result["finding_id"],),
    ).fetchall()

    assert [row["dimension_id"] for row in mappings] == [
        "products",
        "technical_capabilities",
    ]


def test_candidate_without_research_dimensions_can_be_promoted(db):
    db.execute(
        """
        DELETE FROM candidate_research_dimension_mappings
        WHERE candidate_id = 1
        """
    )
    db.commit()

    result = promote_candidate(db, 1)

    assert result["promoted"] is True

    count = db.execute(
        """
        SELECT COUNT(*)
        FROM finding_research_dimension_mappings
        WHERE finding_id = ?
        """,
        (result["finding_id"],),
    ).fetchone()[0]

    assert count == 0


def test_repeated_promotion_does_not_duplicate_dimension_mappings(db):
    first = promote_candidate(db, 1)
    second = promote_candidate(db, 1)

    assert first["promoted"] is True
    assert second["status"] == "already_promoted"

    count = db.execute(
        """
        SELECT COUNT(*)
        FROM finding_research_dimension_mappings
        WHERE finding_id = ?
        """,
        (first["finding_id"],),
    ).fetchone()[0]

    assert count == 2

