import sqlite3

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.dependencies import get_db
from app.routes.research_intelligence import router


@pytest.fixture
def db_connection():
    connection = sqlite3.connect(
        ":memory:",
        check_same_thread=False,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    connection.executescript(
        """
        CREATE TABLE companies (
            id INTEGER PRIMARY KEY,
            company_name TEXT NOT NULL
        );

        CREATE TABLE research_runs (
            id INTEGER PRIMARY KEY,
            company_id INTEGER NOT NULL REFERENCES companies(id)
        );

        CREATE TABLE evidence_sources (
            id INTEGER PRIMARY KEY,
            run_id INTEGER NOT NULL REFERENCES research_runs(id),
            source_type TEXT NOT NULL,
            source_name TEXT,
            source_url TEXT,
            title TEXT,
            source_date TEXT,
            retrieved_at TEXT NOT NULL
        );

        CREATE TABLE research_findings (
            id INTEGER PRIMARY KEY,
            run_id INTEGER NOT NULL REFERENCES research_runs(id),
            source_id INTEGER NOT NULL REFERENCES evidence_sources(id),
            title TEXT NOT NULL,
            finding TEXT NOT NULL,
            evidence_quote TEXT NOT NULL,
            confidence TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE finding_research_dimension_mappings (
            id INTEGER PRIMARY KEY,
            finding_id INTEGER NOT NULL REFERENCES research_findings(id),
            dimension_id TEXT NOT NULL
        );

        CREATE TABLE extraction_candidates (
            id INTEGER PRIMARY KEY,
            promoted_finding_id INTEGER REFERENCES research_findings(id)
        );

        CREATE TABLE research_review_decisions (
            id INTEGER PRIMARY KEY,
            finding_id INTEGER NOT NULL REFERENCES research_findings(id),
            decision TEXT NOT NULL,
            rationale TEXT,
            reviewer_label TEXT,
            reviewed_at TEXT
        );
        """
    )

    connection.executemany(
        "INSERT INTO companies (id, company_name) VALUES (?, ?)",
        [(1, "Aster Defence"), (2, "Bharat Systems")],
    )
    connection.executemany(
        "INSERT INTO research_runs (id, company_id) VALUES (?, ?)",
        [(11, 1), (22, 2)],
    )
    connection.executemany(
        """
        INSERT INTO evidence_sources
        (id, run_id, source_type, source_name, source_url, title,
         source_date, retrieved_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (101, 11, "webpage", "Company website",
             "https://aster.example/capabilities", "Capabilities",
             "2026-12-01", "2026-12-02T10:00:00"),
            (202, 22, "pdf", "Annual report",
             "https://bharat.example/report.pdf", "Annual Report",
             "2026-11-01", "2026-11-03T10:00:00"),
        ],
    )
    connection.executemany(
        """
        INSERT INTO research_findings
        (id, run_id, source_id, title, finding, evidence_quote,
         confidence, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (1001, 11, 101, "Manufacturing capability",
             "The company operates a precision manufacturing facility.",
             "precision manufacturing facility", "high", "accepted",
             "2026-12-03T10:00:00"),
            (1002, 11, 101, "Pending export claim",
             "The company reports an overseas supply relationship.",
             "overseas supply relationship", "medium", "pending",
             "2026-12-04T10:00:00"),
            (2001, 22, 202, "Electronics production",
             "The company manufactures electronic subsystems.",
             "manufactures electronic subsystems", "medium", "accepted",
             "2026-12-05T10:00:00"),
            (2002, 22, 202, "Rejected claim",
             "A previously extracted claim was rejected.",
             "previously extracted claim", "low", "rejected",
             "2026-12-06T10:00:00"),
        ],
    )
    connection.executemany(
        """
        INSERT INTO finding_research_dimension_mappings
        (finding_id, dimension_id) VALUES (?, ?)
        """,
        [
            (1001, "technical_capabilities"),
            (1001, "infrastructure"),
            (1002, "exports"),
            (2001, "technical_capabilities"),
            (2002, "exports"),
        ],
    )
    connection.execute(
        "INSERT INTO extraction_candidates (id, promoted_finding_id) VALUES (?, ?)",
        (501, 1001),
    )
    connection.execute(
        """
        INSERT INTO research_review_decisions
        (id, finding_id, decision, rationale, reviewer_label, reviewed_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (601, 1001, "accepted", "Evidence checked", "Analyst",
         "2026-12-03T12:00:00"),
    )
    connection.commit()

    yield connection
    connection.close()


@pytest.fixture
def client(db_connection):
    app = FastAPI()
    app.include_router(router)

    def override_get_db():
        yield db_connection

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_company_findings_returns_accepted_by_default(client):
    response = client.get("/companies/1/research-findings")

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["finding_id"] == 1001
    assert payload[0]["company_name"] == "Aster Defence"
    assert payload[0]["research_dimensions"] == [
        "infrastructure",
        "technical_capabilities",
    ]


def test_company_findings_filters_by_dimension(client):
    response = client.get(
        "/companies/1/research-findings",
        params={"dimension_id": "technical_capabilities"},
    )

    assert response.status_code == 200
    assert [item["finding_id"] for item in response.json()] == [1001]


def test_company_findings_returns_404_for_unknown_company(client):
    response = client.get("/companies/999/research-findings")

    assert response.status_code == 404
    assert response.json()["detail"] == "Company not found."


def test_company_findings_supports_status_filter(client):
    response = client.get(
        "/companies/1/research-findings",
        params={"status": "pending"},
    )

    assert response.status_code == 200
    assert [item["finding_id"] for item in response.json()] == [1002]


def test_dimension_endpoint_returns_findings_across_companies(client):
    response = client.get(
        "/research-findings/by-dimension/technical_capabilities"
    )

    assert response.status_code == 200
    assert {item["finding_id"] for item in response.json()} == {1001, 2001}


def test_dimension_endpoint_can_filter_by_company(client):
    response = client.get(
        "/research-findings/by-dimension/technical_capabilities",
        params={"company_id": 2},
    )

    assert response.status_code == 200
    assert [item["finding_id"] for item in response.json()] == [2001]


def test_finding_detail_includes_source_and_review_provenance(client):
    response = client.get("/research-findings/1001")

    assert response.status_code == 200
    payload = response.json()
    assert payload["source_name"] == "Company website"
    assert payload["source_url"] == "https://aster.example/capabilities"
    assert payload["candidate_id"] == 501
    assert payload["human_review_decision"] == "accepted"
    assert payload["human_review_rationale"] == "Evidence checked"
    assert payload["reviewer_label"] == "Analyst"
    assert payload["research_dimensions"] == [
        "infrastructure",
        "technical_capabilities",
    ]


def test_finding_detail_hides_pending_by_default(client):
    response = client.get("/research-findings/1002")

    assert response.status_code == 404


def test_finding_detail_can_return_pending_when_explicit(client):
    response = client.get(
        "/research-findings/1002",
        params={"status": "pending"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "pending"


def test_finding_detail_can_return_rejected_when_explicit(client):
    response = client.get(
        "/research-findings/2002",
        params={"status": "rejected"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"


@pytest.mark.parametrize(
    ("path", "params"),
    [
        ("/companies/1/research-findings", {"limit": 0}),
        ("/companies/1/research-findings", {"limit": 501}),
        ("/companies/1/research-findings", {"offset": -1}),
        ("/companies/1/research-findings", {"status": "unknown"}),
        ("/research-findings/by-dimension/technical_capabilities",
         {"company_id": -1}),
        ("/research-findings/1001", {"status": "unknown"}),
    ],
)
def test_invalid_query_parameters_return_422(client, path, params):
    response = client.get(path, params=params)

    assert response.status_code == 422


def test_invalid_finding_id_returns_422(client):
    response = client.get("/research-findings/0")

    assert response.status_code == 422


def test_missing_finding_returns_404(client):
    response = client.get("/research-findings/9999")

    assert response.status_code == 404


def test_pagination_limit_and_offset_are_applied(client):
    response = client.get(
        "/research-findings/by-dimension/technical_capabilities",
        params={"limit": 1, "offset": 1},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["finding_id"] == 1001
