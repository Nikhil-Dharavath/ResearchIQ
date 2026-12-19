import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.ai import research_pipeline
from app.configurations.defence_indigenisation import (
    DEFENCE_INDIGENISATION_CONFIG,
)
from app.database import connection as database_connection
from app.database.init_db import init_db
from app.dependencies import get_db
from app.main import app
from app.schemas.research import CompanyResearchExtraction
from app.services import candidate_validation_service


# One supporting quote for each of three criteria, half of the six.
QUOTES = {
    "process_capability": "machines aluminium components on CNC mills",
    "quality_certification": "certified to ISO 9001:2015",
    "related_supply_history": "supplied brackets to a railway coach maker",
}


@pytest.fixture
def db(tmp_path, monkeypatch):
    """A new database built the way the app builds it, migrations included."""

    path = tmp_path / "data" / "test.db"
    monkeypatch.setattr(database_connection, "DB_PATH", path)
    init_db()

    connection = sqlite3.connect(path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    yield connection
    connection.close()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def fake_models(monkeypatch):
    """Replace the two model calls. Everything else runs for real."""

    extraction = CompanyResearchExtraction(
        findings=[
            {
                "title": f"Finding for {criterion}",
                "finding": f"The company {quote}.",
                "source_key": "SRC-001",
                "criterion_mappings": [
                    {
                        "criterion": criterion,
                        "evidence_direction": "supports",
                    }
                ],
                "evidence_quote": quote,
                "confidence": "high",
            }
            for criterion, quote in QUOTES.items()
        ]
    )
    usage = {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}
    monkeypatch.setattr(
        research_pipeline,
        "_extract_structured_research",
        lambda source_material, instructions: (extraction, usage),
    )
    monkeypatch.setattr(
        candidate_validation_service,
        "evaluate_semantic_entailment",
        lambda candidate_id, **kwargs: {
            "candidate_id": candidate_id,
            "validation_type": "semantic_entailment",
            "status": "passed",
            "reasoning": "The quote states the finding.",
        },
    )


@pytest.fixture
def company_id(client):
    response = client.post(
        "/companies/", json={"company_name": "Example Precision Works"}
    )
    assert response.status_code == 201
    return response.json()["id"]


def research(client, company_id):
    response = client.post(
        f"/companies/{company_id}/research",
        json={
            "sources": [
                {
                    "source_key": "SRC-001",
                    "source_type": "webpage",
                    "source_name": "Company website",
                    "source_url": "https://example.com/",
                    "content": ". ".join(QUOTES.values()),
                }
            ]
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def review_all(client, decision):
    queue = client.get("/research-candidates/pending-review").json()["items"]
    for item in queue:
        response = client.post(
            f"/research-candidates/{item['candidate_id']}/review",
            json={
                "decision": decision,
                "rationale": "Checked against the source.",
                "reviewer_label": "Reviewer",
            },
        )
        assert response.status_code == 200, response.text
    return len(queue)


def test_research_uses_defence_criteria_by_default(
    client, db, company_id, fake_models
):
    research(client, company_id)

    run = db.execute("SELECT product_id FROM research_runs").fetchone()
    assert run["product_id"] == "defence_indigenisation"


def test_findings_count_only_after_a_person_accepts_them(
    client, company_id, fake_models
):
    research(client, company_id)

    before = client.get(f"/companies/{company_id}/qualification").json()
    assert before["evidence_coverage"] == 0
    assert before["qualification_level"] == "insufficient_evidence"

    assert review_all(client, "accepted") == 3

    after = client.get(f"/companies/{company_id}/qualification").json()
    assert after["evidence_coverage"] == 50
    assert after["total_score"] == 30
    assert after["qualification_level"] == "high"

    criteria = {item["criterion"]: item for item in after["criteria"]}
    certification = criteria["quality_certification"]
    assert certification["status"] == "supported"
    evidence = certification["evidence_items"][0]
    assert evidence["evidence_quote"] == QUOTES["quality_certification"]
    assert evidence["source_url"] == "https://example.com/"

    # Missing information is unknown, never a "no".
    assert criteria["testing_capability"]["status"] == "unknown"


def test_rejected_findings_never_count(client, company_id, fake_models):
    research(client, company_id)
    review_all(client, "rejected")

    result = client.get(f"/companies/{company_id}/qualification").json()
    assert result["evidence_coverage"] == 0


def test_unknown_company_returns_404(client):
    assert client.get("/companies/999/qualification").status_code == 404


def test_finding_for_a_removed_criterion_returns_409(
    client, db, company_id, fake_models
):
    research(client, company_id)
    review_all(client, "accepted")
    db.execute("UPDATE finding_criterion_mappings SET criterion = 'retired'")

    response = client.get(f"/companies/{company_id}/qualification")
    assert response.status_code == 409
    assert "retired" in response.json()["detail"]


def test_every_defence_criterion_is_weighted_equally():
    weights = {
        item["weight"]
        for item in DEFENCE_INDIGENISATION_CONFIG["criteria"].values()
    }
    assert len(weights) == 1


def test_first_start_creates_the_data_folder(db, tmp_path):
    assert (tmp_path / "data" / "test.db").exists()
