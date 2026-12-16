
import sqlite3


def migrate_validation_attempts(connection: sqlite3.Connection) -> None:
    """
    Add validation-attempt tracking to existing databases
    and associate historical validation results with
    synthetic legacy attempts.
    """

    connection.execute("BEGIN IMMEDIATE")

    try:
        # Check whether the attempt_id column already exists.
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(candidate_validation_results)"
            )
        }

        if "attempt_id" not in columns:
            connection.execute("""
                ALTER TABLE candidate_validation_results
                ADD COLUMN attempt_id INTEGER
                REFERENCES validation_attempts(id)
                ON DELETE CASCADE
            """)

        # Create an index for attempt-based result retrieval.
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_candidate_validation_attempt
            ON candidate_validation_results(attempt_id)
        """)

        # Find research runs containing historical results
        # that have not yet been associated with an attempt.
        historical_runs = connection.execute("""
            SELECT
                ec.run_id,
                MIN(cvr.validated_at) AS first_validated_at,
                MAX(cvr.validated_at) AS last_validated_at
            FROM candidate_validation_results cvr
            JOIN extraction_candidates ec
                ON ec.id = cvr.candidate_id
            WHERE cvr.attempt_id IS NULL
            GROUP BY ec.run_id
            ORDER BY ec.run_id
        """).fetchall()

        for run in historical_runs:
            run_id = run["run_id"]

            # Reuse an existing synthetic legacy attempt
            # if the migration has already created one.
            attempt = connection.execute("""
                SELECT id
                FROM validation_attempts
                WHERE run_id = ?
                  AND prompt_version = 'legacy-untracked'
                ORDER BY attempt_number
                LIMIT 1
            """, (run_id,)).fetchone()

            if attempt is None:
                next_number = connection.execute("""
                    SELECT COALESCE(MAX(attempt_number), 0) + 1
                    FROM validation_attempts
                    WHERE run_id = ?
                """, (run_id,)).fetchone()[0]

                cursor = connection.execute("""
                    INSERT INTO validation_attempts (
                        run_id,
                        attempt_number,
                        status,
                        model_name,
                        prompt_version,
                        started_at,
                        completed_at
                    )
                    VALUES (?, ?, 'completed', NULL,
                            'legacy-untracked', ?, ?)
                """, (
                    run_id,
                    next_number,
                    run["first_validated_at"],
                    run["last_validated_at"],
                ))

                attempt_id = cursor.lastrowid
            else:
                attempt_id = attempt["id"]

            # Associate all unlinked historical results
            # belonging to this research run.
            connection.execute("""
                UPDATE candidate_validation_results
                SET attempt_id = ?
                WHERE attempt_id IS NULL
                  AND candidate_id IN (
                      SELECT id
                      FROM extraction_candidates
                      WHERE run_id = ?
                  )
            """, (attempt_id, run_id))

        connection.commit()

    except Exception:
        connection.rollback()
        raise


def migrate_research_review_decisions(
    connection: sqlite3.Connection,
) -> None:
    """
    Create the append-only human review decision history.

    Automated validation results remain separate and immutable.
    Human decisions record acceptance or rejection independently.
    """

    connection.execute("BEGIN IMMEDIATE")

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS research_review_decisions (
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
                    REFERENCES extraction_candidates(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (finding_id)
                    REFERENCES research_findings(id)
                    ON DELETE SET NULL
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_review_decisions_candidate
            ON research_review_decisions(candidate_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_review_decisions_finding
            ON research_review_decisions(finding_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_review_decisions_reviewed_at
            ON research_review_decisions(reviewed_at)
        """)

        connection.commit()

    except Exception:
        connection.rollback()
        raise





def migrate_research_dimensions(
    connection: sqlite3.Connection,
) -> None:
    """
    Add dimension mappings for extracted candidates
    and promoted research findings.
    """

    connection.execute("BEGIN IMMEDIATE")

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS candidate_research_dimension_mappings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                candidate_id INTEGER NOT NULL,
                dimension_id TEXT NOT NULL
                    CHECK (length(trim(dimension_id)) > 0),

                UNIQUE (candidate_id, dimension_id),

                FOREIGN KEY (candidate_id)
                    REFERENCES extraction_candidates(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS finding_research_dimension_mappings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                finding_id INTEGER NOT NULL,
                dimension_id TEXT NOT NULL
                    CHECK (length(trim(dimension_id)) > 0),

                UNIQUE (finding_id, dimension_id),

                FOREIGN KEY (finding_id)
                    REFERENCES research_findings(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_candidate_research_dimension
            ON candidate_research_dimension_mappings(dimension_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_finding_research_dimension
            ON finding_research_dimension_mappings(dimension_id)
        """)

        connection.commit()

    except Exception:
        connection.rollback()
        raise
