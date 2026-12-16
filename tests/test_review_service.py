
import sqlite3

import pytest

from app.services.review_service import review_candidate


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
            UNIQUE (id, run_id),
            FOREIGN KEY (run_id)
                REFERENCES research_runs(id)
        );

        CREATE TABLE research_findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL,
            source_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            finding TEXT NOT NULL,
            evidence_quote TEXT NOT NULL,
            confidence TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'accepted', 'rejected')),
            FOREIGN KEY (run_id)
                REFERENCES research_runs(id),
            FOREIGN KEY (source_id, run_id)
                REFERENCES evidence_sources(id, run_id)
        );

        CREATE TABLE extraction_candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL,
            source_id INTEGER,
            title TEXT NOT NULL,
            finding TEXT NOT NULL,
            evidence_quote TEXT NOT NULL,
            confidence TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'rejected', 'promoted')),
            promoted_finding_id INTEGER UNIQUE,
            FOREIGN KEY (run_id)
                REFERENCES research_runs(id),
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
            UNIQUE (candidate_id, criterion),
            FOREIGN KEY (candidate_id)
                REFERENCES extraction_candidates(id)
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
            dimension_id TEXT NOT NULL CHECK (length(trim(dimension_id)) > 0),
            UNIQUE (candidate_id, dimension_id),
            FOREIGN KEY (candidate_id)
                REFERENCES extraction_candidates(id)
                ON DELETE CASCADE
        );

        CREATE TABLE finding_research_dimension_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            finding_id INTEGER NOT NULL,
            dimension_id TEXT NOT NULL CHECK (length(trim(dimension_id)) > 0),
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
            UNIQUE (run_id, attempt_number),
            FOREIGN KEY (run_id)
                REFERENCES research_runs(id)
        );

        CREATE TABLE candidate_validation_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            attempt_id INTEGER NOT NULL,
            validation_type TEXT NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (candidate_id)
                REFERENCES extraction_candidates(id),
            FOREIGN KEY (attempt_id)
                REFERENCES validation_attempts(id)
        );

        CREATE TABLE research_review_decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            finding_id INTEGER,
            decision TEXT NOT NULL
                CHECK (decision IN ('accepted', 'rejected')),
            rationale TEXT NOT NULL
                CHECK (length(trim(rationale)) > 0),
            reviewer_id TEXT,
            reviewer_label TEXT NOT NULL
                CHECK (length(trim(reviewer_label)) > 0),
            reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (candidate_id)
                REFERENCES extraction_candidates(id),
            FOREIGN KEY (finding_id)
                REFERENCES research_findings(id)
        );
    """)

    connection.execute(
        "INSERT INTO research_runs (id) VALUES (1)"
    )

    connection.execute("""
        INSERT INTO evidence_sources (
            id, run_id, source_key, content
        )
        VALUES (
            1, 1, 'SRC-001', 'Verified source content'
        )
    """)

    connection.execute("""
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
    """)

    connection.executemany("""
        INSERT INTO candidate_criterion_mappings (
            candidate_id, criterion, evidence_direction
        )
        VALUES (?, ?, ?)
    """, [
        (1, "solar_epc_fit", "supports"),
        (1, "tender_activity", "contradicts"),
    ])

    connection.executemany("""
        INSERT INTO candidate_research_dimension_mappings (
            candidate_id, dimension_id
        )
        VALUES (?, ?)
    """, [
        (1, "products"),
        (1, "technical_capabilities"),
    ])

    connection.execute("""
        INSERT INTO validation_attempts (
            id, run_id, attempt_number, status
        )
        VALUES (1, 1, 1, 'completed')
    """)

    connection.executemany("""
        INSERT INTO candidate_validation_results (
            candidate_id, attempt_id, validation_type, status
        )
        VALUES (?, 1, ?, ?)
    """, [
        (1, "source_attribution", "passed"),
        (1, "quote_authenticity", "passed"),
        (1, "semantic_entailment", "inconclusive"),
    ])

    connection.commit()

    yield connection
    connection.close()


def create_pending_finding(db):
    cursor = db.execute("""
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
            1, 1,
            'Solar project execution',
            'The company completed 50 MW of solar projects.',
            'The company completed 50 MW of solar projects.',
            'high',
            'pending'
        )
    """)

    finding_id = cursor.lastrowid

    db.execute("""
        UPDATE extraction_candidates
        SET status = 'promoted',
            promoted_finding_id = ?
        WHERE id = 1
    """, (finding_id,))

    db.execute("""
        INSERT INTO finding_criterion_mappings (
            finding_id, criterion, evidence_direction
        )
        SELECT ?, criterion, evidence_direction
        FROM candidate_criterion_mappings
        WHERE candidate_id = 1
    """, (finding_id,))

    db.commit()
    return finding_id


def review(db, decision="accepted", **overrides):
    arguments = {
        "connection": db,
        "candidate_id": 1,
        "decision": decision,
        "rationale": "Evidence reviewed and decision justified.",
        "reviewer_label": "Test Reviewer",
        "reviewer_id": None,
    }
    arguments.update(overrides)

    return review_candidate(**arguments)


def get_review_decisions(db):
    return db.execute("""
        SELECT *
        FROM research_review_decisions
        ORDER BY id
    """).fetchall()


def test_accept_inconclusive_candidate_creates_accepted_finding(db):
    result = review(db, "accepted")

    assert result["status"] == "accepted"
    assert result["candidate_id"] == 1
    assert result["finding_id"] is not None

    finding = db.execute("""
        SELECT *
        FROM research_findings
        WHERE id = ?
    """, (result["finding_id"],)).fetchone()

    assert finding["status"] == "accepted"

    candidate = db.execute("""
        SELECT status, promoted_finding_id
        FROM extraction_candidates
        WHERE id = 1
    """).fetchone()

    assert candidate["status"] == "promoted"
    assert candidate["promoted_finding_id"] == result["finding_id"]

    decisions = get_review_decisions(db)

    assert len(decisions) == 1
    assert decisions[0]["decision"] == "accepted"
    assert decisions[0]["finding_id"] == result["finding_id"]


def test_accept_inconclusive_candidate_transfers_criterion_mappings(db):
    result = review(db, "accepted")

    mappings = db.execute("""
        SELECT criterion, evidence_direction
        FROM finding_criterion_mappings
        WHERE finding_id = ?
        ORDER BY criterion
    """, (result["finding_id"],)).fetchall()

    assert len(mappings) == 2

    assert mappings[0]["criterion"] == "solar_epc_fit"
    assert mappings[0]["evidence_direction"] == "supports"

    assert mappings[1]["criterion"] == "tender_activity"
    assert mappings[1]["evidence_direction"] == "contradicts"


def test_accept_inconclusive_candidate_transfers_research_dimensions(db):
    result = review(db, "accepted")

    mappings = db.execute("""
        SELECT dimension_id
        FROM finding_research_dimension_mappings
        WHERE finding_id = ?
        ORDER BY dimension_id
    """, (result["finding_id"],)).fetchall()

    assert [row["dimension_id"] for row in mappings] == [
        "products",
        "technical_capabilities",
    ]


def test_reject_inconclusive_candidate_does_not_create_finding(db):
    result = review(db, "rejected")

    assert result["status"] == "rejected"
    assert result["candidate_id"] == 1

    candidate = db.execute("""
        SELECT status, promoted_finding_id
        FROM extraction_candidates
        WHERE id = 1
    """).fetchone()

    assert candidate["status"] == "rejected"
    assert candidate["promoted_finding_id"] is None

    finding_count = db.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0]

    assert finding_count == 0

    decisions = get_review_decisions(db)

    assert len(decisions) == 1
    assert decisions[0]["decision"] == "rejected"
    assert decisions[0]["finding_id"] is None


def test_accept_pending_finding_updates_finding_status(db):
    finding_id = create_pending_finding(db)

    result = review(db, "accepted")

    assert result["finding_id"] == finding_id
    assert result["status"] == "accepted"

    finding = db.execute("""
        SELECT status
        FROM research_findings
        WHERE id = ?
    """, (finding_id,)).fetchone()

    assert finding["status"] == "accepted"

    decisions = get_review_decisions(db)

    assert len(decisions) == 1
    assert decisions[0]["finding_id"] == finding_id


def test_reject_pending_finding_updates_finding_status(db):
    finding_id = create_pending_finding(db)

    result = review(db, "rejected")

    assert result["finding_id"] == finding_id
    assert result["status"] == "rejected"

    finding = db.execute("""
        SELECT status
        FROM research_findings
        WHERE id = ?
    """, (finding_id,)).fetchone()

    assert finding["status"] == "rejected"

    candidate = db.execute("""
        SELECT status
        FROM extraction_candidates
        WHERE id = 1
    """).fetchone()

    # The candidate remains promoted because the finding exists.
    assert candidate["status"] == "promoted"


def test_missing_validation_prevents_human_review(db):
    db.execute("""
        DELETE FROM candidate_validation_results
        WHERE validation_type = 'semantic_entailment'
    """)
    db.commit()

    with pytest.raises(ValueError, match="validation"):
        review(db, "accepted")

    assert db.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0] == 0

    assert len(get_review_decisions(db)) == 0


def test_failed_validation_cannot_be_overridden_by_human(db):
    db.execute("""
        UPDATE candidate_validation_results
        SET status = 'failed'
        WHERE validation_type = 'semantic_entailment'
    """)
    db.commit()

    with pytest.raises(ValueError, match="failed"):
        review(db, "accepted")

    candidate = db.execute("""
        SELECT status
        FROM extraction_candidates
        WHERE id = 1
    """).fetchone()

    assert candidate["status"] == "pending"
    assert len(get_review_decisions(db)) == 0


def test_latest_completed_attempt_is_authoritative_for_review(db):
    db.execute("""
        INSERT INTO validation_attempts (
            id, run_id, attempt_number, status
        )
        VALUES (2, 1, 2, 'completed')
    """)

    # Newer attempt has only two validation results.
    db.executemany("""
        INSERT INTO candidate_validation_results (
            candidate_id, attempt_id, validation_type, status
        )
        VALUES (1, 2, ?, 'passed')
    """, [
        ("source_attribution",),
        ("quote_authenticity",),
    ])

    db.commit()

    with pytest.raises(ValueError, match="validation"):
        review(db, "accepted")

    assert db.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0] == 0

    assert len(get_review_decisions(db)) == 0


def test_candidate_without_resolved_source_cannot_be_accepted(db):
    db.execute("""
        UPDATE extraction_candidates
        SET source_id = NULL
        WHERE id = 1
    """)
    db.commit()

    with pytest.raises(ValueError, match="source"):
        review(db, "accepted")

    assert db.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0] == 0

    assert len(get_review_decisions(db)) == 0


def test_duplicate_review_is_rejected(db):
    review(db, "accepted")

    with pytest.raises(ValueError, match="review"):
        review(db, "rejected")

    assert len(get_review_decisions(db)) == 1


def test_unknown_candidate_is_rejected(db):
    with pytest.raises(ValueError, match="not found"):
        review(db, "accepted", candidate_id=999)

    assert len(get_review_decisions(db)) == 0


def test_invalid_decision_is_rejected(db):
    with pytest.raises(ValueError, match="decision"):
        review(db, "maybe")

    assert len(get_review_decisions(db)) == 0


def test_empty_rationale_is_rejected(db):
    with pytest.raises(ValueError, match="rationale"):
        review(db, "accepted", rationale="   ")

    assert len(get_review_decisions(db)) == 0


def test_empty_reviewer_label_is_rejected(db):
    with pytest.raises(ValueError, match="reviewer"):
        review(db, "accepted", reviewer_label=" ")

    assert len(get_review_decisions(db)) == 0


def test_review_failure_rolls_back_all_changes(db):
    # Simulate a failure while recording the review decision.
    db.execute("""
        CREATE TRIGGER fail_review_insert
        BEFORE INSERT ON research_review_decisions
        BEGIN
            SELECT RAISE(ABORT, 'simulated review failure');
        END;
    """)
    db.commit()

    with pytest.raises(sqlite3.IntegrityError):
        review(db, "accepted")

    # No partially created finding.
    assert db.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0] == 0

    # Candidate remains untouched.
    candidate = db.execute("""
        SELECT status, promoted_finding_id
        FROM extraction_candidates
        WHERE id = 1
    """).fetchone()

    assert candidate["status"] == "pending"
    assert candidate["promoted_finding_id"] is None

    # No partial decision.
    assert len(get_review_decisions(db)) == 0


def test_review_records_reviewer_attribution(db):
    result = review(
        db,
        "accepted",
        reviewer_id="user-123",
        reviewer_label="Research Analyst",
        rationale="Source and evidence independently reviewed.",
    )

    decision = get_review_decisions(db)[0]

    assert decision["reviewer_id"] == "user-123"
    assert decision["reviewer_label"] == "Research Analyst"
    assert decision["rationale"] == (
        "Source and evidence independently reviewed."
    )
    assert decision["decision"] == "accepted"
    assert result["finding_id"] is not None
