
import sqlite3

import pytest

from app.database.migrations import migrate_research_review_decisions


@pytest.fixture
def connection():
    """Create a minimal database with the parent tables required by review decisions."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    conn.executescript(
        """
        CREATE TABLE research_runs (
            id INTEGER PRIMARY KEY
        );

        CREATE TABLE research_findings (
            id INTEGER PRIMARY KEY,
            run_id INTEGER NOT NULL,
            FOREIGN KEY (run_id) REFERENCES research_runs(id)
        );

        CREATE TABLE extraction_candidates (
            id INTEGER PRIMARY KEY,
            run_id INTEGER NOT NULL,
            promoted_finding_id INTEGER,
            FOREIGN KEY (run_id) REFERENCES research_runs(id),
            FOREIGN KEY (promoted_finding_id)
                REFERENCES research_findings(id)
        );

        INSERT INTO research_runs (id) VALUES (1);
        INSERT INTO research_findings (id, run_id) VALUES (10, 1);
        INSERT INTO extraction_candidates (id, run_id, promoted_finding_id)
        VALUES (100, 1, 10);
        """
    )

    yield conn
    conn.close()


def test_migration_creates_review_decisions_table(connection):
    migrate_research_review_decisions(connection)

    table = connection.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name = 'research_review_decisions'
        """
    ).fetchone()

    assert table is not None

    columns = {
        row["name"]
        for row in connection.execute(
            "PRAGMA table_info(research_review_decisions)"
        ).fetchall()
    }

    assert {
        "id",
        "candidate_id",
        "finding_id",
        "decision",
        "rationale",
        "reviewer_id",
        "reviewer_label",
        "reviewed_at",
    }.issubset(columns)


def test_migration_is_idempotent(connection):
    migrate_research_review_decisions(connection)
    migrate_research_review_decisions(connection)

    tables = connection.execute(
        """
        SELECT COUNT(*) AS count
        FROM sqlite_master
        WHERE type = 'table'
          AND name = 'research_review_decisions'
        """
    ).fetchone()

    assert tables["count"] == 1


def test_migration_preserves_existing_research_data(connection):
    migrate_research_review_decisions(connection)

    candidate = connection.execute(
        "SELECT id, promoted_finding_id FROM extraction_candidates WHERE id = 100"
    ).fetchone()

    finding = connection.execute(
        "SELECT id FROM research_findings WHERE id = 10"
    ).fetchone()

    assert candidate["id"] == 100
    assert candidate["promoted_finding_id"] == 10
    assert finding["id"] == 10


def test_review_decision_can_reference_candidate_and_finding(connection):
    migrate_research_review_decisions(connection)

    connection.execute(
        """
        INSERT INTO research_review_decisions (
            candidate_id,
            finding_id,
            decision,
            rationale,
            reviewer_label
        )
        VALUES (100, 10, 'accepted', 'Evidence verified.', 'Reviewer')
        """
    )

    decision = connection.execute(
        "SELECT * FROM research_review_decisions"
    ).fetchone()

    assert decision["candidate_id"] == 100
    assert decision["finding_id"] == 10
    assert decision["decision"] == "accepted"
    assert decision["rationale"] == "Evidence verified."
    assert decision["reviewer_label"] == "Reviewer"
    assert decision["reviewed_at"] is not None


def test_review_decision_rejects_invalid_decision(connection):
    migrate_research_review_decisions(connection)

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            """
            INSERT INTO research_review_decisions (
                candidate_id,
                decision,
                rationale,
                reviewer_label
            )
            VALUES (100, 'maybe', 'Unclear evidence.', 'Reviewer')
            """
        )


def test_review_decision_requires_non_empty_rationale(connection):
    migrate_research_review_decisions(connection)

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            """
            INSERT INTO research_review_decisions (
                candidate_id,
                decision,
                rationale,
                reviewer_label
            )
            VALUES (100, 'accepted', '   ', 'Reviewer')
            """
        )


def test_review_decision_enforces_candidate_foreign_key(connection):
    migrate_research_review_decisions(connection)

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            """
            INSERT INTO research_review_decisions (
                candidate_id,
                decision,
                rationale,
                reviewer_label
            )
            VALUES (999, 'accepted', 'Evidence verified.', 'Reviewer')
            """
        )


def test_review_decision_enforces_finding_foreign_key(connection):
    migrate_research_review_decisions(connection)

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            """
            INSERT INTO research_review_decisions (
                candidate_id,
                finding_id,
                decision,
                rationale,
                reviewer_label
            )
            VALUES (100, 999, 'accepted', 'Evidence verified.', 'Reviewer')
            """
        )


def test_review_decisions_preserve_multiple_decision_events(connection):
    """The table retains decision history instead of overwriting earlier decisions."""
    migrate_research_review_decisions(connection)

    connection.execute(
        """
        INSERT INTO research_review_decisions (
            candidate_id,
            finding_id,
            decision,
            rationale,
            reviewer_label
        )
        VALUES (100, 10, 'rejected', 'Initial review.', 'Reviewer')
        """
    )

    connection.execute(
        """
        INSERT INTO research_review_decisions (
            candidate_id,
            finding_id,
            decision,
            rationale,
            reviewer_label
        )
        VALUES (100, 10, 'accepted', 'Reconsidered with additional evidence.', 'Reviewer')
        """
    )

    decisions = connection.execute(
        """
        SELECT decision
        FROM research_review_decisions
        WHERE candidate_id = 100
        ORDER BY id
        """
    ).fetchall()

    assert [row["decision"] for row in decisions] == [
        "rejected",
        "accepted",
    ]
