import sqlite3

import pytest

from app.services.research_retrieval_service import (
    get_company_findings,
    get_finding_with_evidence,
    get_findings_by_dimension,
)


@pytest.fixture
def db():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript(
        """
        CREATE TABLE companies (id INTEGER PRIMARY KEY, company_name TEXT NOT NULL);
        CREATE TABLE research_runs (
            id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL
        );
        CREATE TABLE evidence_sources (
            id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL,
            source_type TEXT NOT NULL, source_name TEXT, source_url TEXT,
            title TEXT, source_date TEXT, retrieved_at TEXT
        );
        CREATE TABLE research_findings (
            id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL, source_id INTEGER NOT NULL,
            title TEXT NOT NULL, finding TEXT NOT NULL, evidence_quote TEXT NOT NULL,
            confidence TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT
        );
        CREATE TABLE finding_research_dimension_mappings (
            id INTEGER PRIMARY KEY, finding_id INTEGER NOT NULL, dimension_id TEXT NOT NULL,
            UNIQUE (finding_id, dimension_id)
        );
        CREATE TABLE extraction_candidates (
            id INTEGER PRIMARY KEY, promoted_finding_id INTEGER
        );
        CREATE TABLE research_review_decisions (
            id INTEGER PRIMARY KEY, finding_id INTEGER, decision TEXT,
            rationale TEXT, reviewer_label TEXT, reviewed_at TEXT
        );
        """
    )
    connection.execute("INSERT INTO companies VALUES (1, 'Example Defence Systems')")
    connection.execute("INSERT INTO companies VALUES (2, 'Other Systems')")
    connection.execute("INSERT INTO research_runs VALUES (1, 1)")
    connection.execute("INSERT INTO research_runs VALUES (2, 2)")
    connection.executemany(
        """
        INSERT INTO evidence_sources
            (id, run_id, source_type, source_name, source_url, title,
             source_date, retrieved_at)
        VALUES (?, ?, 'webpage', ?, ?, ?, '2026-12-01', '2026-12-16')
        """,
        [
            (1, 1, "Official website", "https://example.com/capabilities", "Capabilities"),
            (2, 1, "Annual report", "https://example.com/report", "Annual report"),
            (3, 2, "Other company", "https://other.example.com", "Company page"),
        ],
    )
    connection.executemany(
        """
        INSERT INTO research_findings
            (id, run_id, source_id, title, finding, evidence_quote,
             confidence, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'high', ?, ?)
        """,
        [
            (1, 1, 1, "Manufacturing capability",
             "The company manufactures radar subsystems.",
             "manufactures radar subsystems", "accepted", "2026-12-10"),
            (2, 1, 2, "Corporate history",
             "The company was established in 1991.",
             "established in 1991", "accepted", "2026-12-11"),
            (3, 1, 1, "Unreviewed claim",
             "The company is developing a new platform.",
             "developing a new platform", "pending", "2026-12-12"),
            (4, 2, 3, "Other company capability",
             "The other company manufactures sensors.",
             "manufactures sensors", "accepted", "2026-12-13"),
        ],
    )
    connection.executemany(
        """
        INSERT INTO finding_research_dimension_mappings (finding_id, dimension_id)
        VALUES (?, ?)
        """,
        [
            (1, "technical_capabilities"), (1, "products"),
            (2, "identity"), (3, "products"), (4, "technical_capabilities"),
        ],
    )
    connection.execute("INSERT INTO extraction_candidates VALUES (1, 1)")
    connection.execute(
        """
        INSERT INTO research_review_decisions
            (id, finding_id, decision, rationale, reviewer_label, reviewed_at)
        VALUES (1, 1, 'accepted', 'Source supports the claim.',
                'Research reviewer', '2026-12-12')
        """
    )
    connection.commit()
    yield connection
    connection.close()


def test_company_findings_default_to_accepted(db):
    results = get_company_findings(db, 1)
    assert [item["finding_id"] for item in results] == [2, 1]
    assert all(item["status"] == "accepted" for item in results)


def test_company_findings_can_filter_by_dimension(db):
    results = get_company_findings(db, 1, dimension_id="technical_capabilities")
    assert [item["finding_id"] for item in results] == [1]
    assert results[0]["research_dimensions"] == ["products", "technical_capabilities"]


def test_pending_findings_require_explicit_status(db):
    results = get_company_findings(db, 1, status="pending")
    assert [item["finding_id"] for item in results] == [3]


def test_dimension_retrieval_can_filter_by_company(db):
    results = get_findings_by_dimension(db, "technical_capabilities", company_id=1)
    assert [item["finding_id"] for item in results] == [1]


def test_dimension_retrieval_across_companies(db):
    results = get_findings_by_dimension(db, "technical_capabilities")
    assert [item["finding_id"] for item in results] == [4, 1]


def test_finding_detail_includes_source_and_human_review(db):
    result = get_finding_with_evidence(db, 1)
    assert result["source_name"] == "Official website"
    assert result["source_url"] == "https://example.com/capabilities"
    assert result["evidence_quote"] == "manufactures radar subsystems"
    assert result["human_review_decision"] == "accepted"
    assert result["reviewer_label"] == "Research reviewer"


def test_finding_detail_hides_pending_by_default(db):
    assert get_finding_with_evidence(db, 3) is None


def test_finding_detail_can_explicitly_include_pending(db):
    result = get_finding_with_evidence(db, 3, status="pending")
    assert result["finding_id"] == 3


def test_invalid_status_is_rejected(db):
    with pytest.raises(ValueError, match="Invalid finding status"):
        get_company_findings(db, 1, status="all")


def test_invalid_company_id_is_rejected(db):
    with pytest.raises(ValueError, match="company_id"):
        get_company_findings(db, 0)
