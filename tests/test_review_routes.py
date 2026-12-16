
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.dependencies import get_db
from app.database.migrations import migrate_research_review_decisions


@pytest.fixture
def client():
    connection = sqlite3.connect(
        ":memory:",
        check_same_thread=False,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    with open("app/database/schema.sql", encoding="utf-8") as file:
        connection.executescript(file.read())

    migrate_research_review_decisions(connection)

    def override_get_db():
        yield connection

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client, connection

    app.dependency_overrides.clear()
    connection.close()


def seed_candidate(
    connection,
    validation_statuses=None,
    promoted=False,
):
    if validation_statuses is None:
        validation_statuses = {
            "source_attribution": "passed",
            "quote_authenticity": "passed",
            "semantic_entailment": "inconclusive",
        }

    cursor = connection.execute(
        """
        INSERT INTO companies (company_name)
        VALUES ('Hartek Group')
        """
    )
    company_id = cursor.lastrowid

    cursor = connection.execute(
        """
        INSERT INTO research_runs (
            company_id,
            product_id,
            config_snapshot_json,
            config_hash,
            model_name,
            status
        )
        VALUES (?, ?, ?, ?, ?, 'completed')
        """,
        (
            company_id,
            "tenderiq",
            json.dumps({"criteria": {}}),
            "test-config-hash",
            "test-model",
        ),
    )
    run_id = cursor.lastrowid

    cursor = connection.execute(
        """
        INSERT INTO evidence_sources (
            run_id,
            source_key,
            source_type,
            source_name,
            source_url,
            content,
            content_hash
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            "source-1",
            "webpage",
            "Company Website",
            "https://example.com",
            "Example source content",
            "test-content-hash",
        ),
    )
    source_id = cursor.lastrowid

    cursor = connection.execute(
        """
        INSERT INTO extraction_candidates (
            run_id,
            source_key,
            source_id,
            raw_candidate_json,
            title,
            finding,
            evidence_quote,
            confidence
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            "source-1",
            source_id,
            json.dumps({"test": True}),
            "Solar EPC capability",
            "The company executes solar EPC projects.",
            "Example evidence quote",
            "high",
        ),
    )
    candidate_id = cursor.lastrowid

    cursor = connection.execute(
        """
        INSERT INTO validation_attempts (
            run_id,
            attempt_number,
            status
        )
        VALUES (?, 1, 'completed')
        """
        ,
        (run_id,),
    )
    attempt_id = cursor.lastrowid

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

    finding_id = None

    if promoted:
        cursor = connection.execute(
            """
            INSERT INTO research_findings (
                run_id,
                source_id,
                title,
                finding,
                evidence_quote,
                confidence,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, 'pending')
            """,
            (
                run_id,
                source_id,
                "Solar EPC capability",
                "The company executes solar EPC projects.",
                "Example evidence quote",
                "high",
            ),
        )
        finding_id = cursor.lastrowid

        connection.execute(
            """
            UPDATE extraction_candidates
            SET
                status = 'promoted',
                promoted_finding_id = ?
            WHERE id = ?
            """,
            (finding_id, candidate_id),
        )

    connection.commit()

    return {
        "company_id": company_id,
        "run_id": run_id,
        "source_id": source_id,
        "candidate_id": candidate_id,
        "finding_id": finding_id,
    }


def test_pending_review_queue_returns_inconclusive_candidate(client):
    test_client, connection = client

    seeded = seed_candidate(connection)

    response = test_client.get(
        "/research-candidates/pending-review"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["review_type"] == "candidate"
    assert data["items"][0]["candidate_id"] == seeded["candidate_id"]
    assert data["items"][0]["finding_id"] is None


def test_pending_review_queue_returns_pending_finding(client):
    test_client, connection = client

    seeded = seed_candidate(
        connection,
        validation_statuses={
            "source_attribution": "passed",
            "quote_authenticity": "passed",
            "semantic_entailment": "passed",
        },
        promoted=True,
    )

    response = test_client.get(
        "/research-candidates/pending-review"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["review_type"] == "finding"
    assert data["items"][0]["candidate_id"] == seeded["candidate_id"]
    assert data["items"][0]["finding_id"] == seeded["finding_id"]


def test_accept_inconclusive_candidate_through_api(client):
    test_client, connection = client

    seeded = seed_candidate(connection)

    response = test_client.post(
        f"/research-candidates/{seeded['candidate_id']}/review",
        json={
            "decision": "accepted",
            "rationale": "The source supports the finding.",
            "reviewer_label": "Research Analyst",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["candidate_id"] == seeded["candidate_id"]
    assert data["decision"] == "accepted"
    assert data["finding_id"] is not None

    finding = connection.execute(
        """
        SELECT status
        FROM research_findings
        WHERE id = ?
        """,
        (data["finding_id"],),
    ).fetchone()

    assert finding["status"] == "accepted"


def test_reject_inconclusive_candidate_through_api(client):
    test_client, connection = client

    seeded = seed_candidate(connection)

    response = test_client.post(
        f"/research-candidates/{seeded['candidate_id']}/review",
        json={
            "decision": "rejected",
            "rationale": "The evidence is insufficient.",
            "reviewer_label": "Research Analyst",
        },
    )

    assert response.status_code == 200
    assert response.json()["decision"] == "rejected"
    assert response.json()["finding_id"] is None

    candidate = connection.execute(
        """
        SELECT status
        FROM extraction_candidates
        WHERE id = ?
        """,
        (seeded["candidate_id"],),
    ).fetchone()

    assert candidate["status"] == "rejected"


def test_accept_pending_finding_through_api(client):
    test_client, connection = client

    seeded = seed_candidate(
        connection,
        validation_statuses={
            "source_attribution": "passed",
            "quote_authenticity": "passed",
            "semantic_entailment": "passed",
        },
        promoted=True,
    )

    response = test_client.post(
        f"/research-candidates/{seeded['candidate_id']}/review",
        json={
            "decision": "accepted",
            "rationale": "Automated validation passed and evidence reviewed.",
            "reviewer_label": "Research Analyst",
        },
    )

    assert response.status_code == 200
    assert response.json()["finding_id"] == seeded["finding_id"]

    finding = connection.execute(
        """
        SELECT status
        FROM research_findings
        WHERE id = ?
        """,
        (seeded["finding_id"],),
    ).fetchone()

    assert finding["status"] == "accepted"


def test_review_nonexistent_candidate_returns_404(client):
    test_client, _ = client

    response = test_client.post(
        "/research-candidates/9999/review",
        json={
            "decision": "accepted",
            "rationale": "Test rationale.",
            "reviewer_label": "Research Analyst",
        },
    )

    assert response.status_code == 404


def test_review_with_invalid_payload_returns_422(client):
    test_client, connection = client

    seeded = seed_candidate(connection)

    response = test_client.post(
        f"/research-candidates/{seeded['candidate_id']}/review",
        json={
            "decision": "maybe",
            "rationale": "Test rationale.",
            "reviewer_label": "Research Analyst",
        },
    )

    assert response.status_code == 422


def test_latest_incomplete_validation_attempt_blocks_review(client):
    test_client, connection = client

    seeded = seed_candidate(connection)

    cursor = connection.execute(
        """
        INSERT INTO validation_attempts (
            run_id,
            attempt_number,
            status
        )
        VALUES (?, 2, 'completed')
        """,
        (seeded["run_id"],),
    )
    attempt_id = cursor.lastrowid

    connection.execute(
        """
        INSERT INTO candidate_validation_results (
            candidate_id,
            attempt_id,
            validation_type,
            status
        )
        VALUES (?, ?, 'source_attribution', 'passed')
        """,
        (seeded["candidate_id"], attempt_id),
    )

    connection.commit()

    response = test_client.post(
        f"/research-candidates/{seeded['candidate_id']}/review",
        json={
            "decision": "accepted",
            "rationale": "Test rationale.",
            "reviewer_label": "Research Analyst",
        },
    )

    assert response.status_code == 409
