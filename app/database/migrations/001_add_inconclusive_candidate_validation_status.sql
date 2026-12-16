-- One-time migration for existing databases.
-- Run this with no active transaction. SQLite requires rebuilding the table
-- to change its CHECK constraint.

PRAGMA foreign_keys = OFF;

BEGIN TRANSACTION;

CREATE TABLE candidate_validation_results_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id INTEGER NOT NULL,
    validation_type TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN (
            'passed',
            'failed',
            'inconclusive',
            'warning',
            'skipped'
        )),
    result_details_json TEXT,
    message TEXT,
    validated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (candidate_id)
        REFERENCES extraction_candidates(id)
        ON DELETE CASCADE
);

INSERT INTO candidate_validation_results_new (
    id,
    candidate_id,
    validation_type,
    status,
    result_details_json,
    message,
    validated_at
)
SELECT
    id,
    candidate_id,
    validation_type,
    status,
    result_details_json,
    message,
    validated_at
FROM candidate_validation_results;

DROP TABLE candidate_validation_results;
ALTER TABLE candidate_validation_results_new
    RENAME TO candidate_validation_results;

CREATE INDEX IF NOT EXISTS idx_candidate_validation_candidate
    ON candidate_validation_results(candidate_id);

COMMIT;

PRAGMA foreign_keys = ON;
