
import json
import sqlite3
from pathlib import Path

import pytest

from app.schemas.research import (
    ResearchRunCreate,
    EvidenceSourceCreate,
    CompanyResearchExtraction,
)
from app.services.research_service import persist_research_extraction


@pytest.fixture
def connection():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row

    db.execute("PRAGMA foreign_keys = ON")

    project_root = Path(__file__).resolve().parents[1]
    schema_path = project_root / "app" / "database" / "schema.sql"

    schema = schema_path.read_text(encoding="utf-8")
    db.executescript(schema)

    # Create a company required by research_runs.
    db.execute("""
        INSERT INTO companies (company_name, industry, business_model)
        VALUES (?, ?, ?)
    """, (
        "Hartek Group",
        "Renewable Energy",
        "Solar EPC",
    ))

    db.commit()

    yield db

    db.close()


@pytest.fixture
def run_data():
    return ResearchRunCreate(
        company_id=1,
        product_id="tenderiq",
        config_snapshot={
            "product_id": "tenderiq",
            "criteria": {
                "solar_epc_fit": {
                    "weight": 20
                }
            }
        },
        config_hash="test-config-hash",
        model_name="test-model",
        prompt_version="v1",
    )


@pytest.fixture
def sources():
    return [
        EvidenceSourceCreate(
            source_key="SRC-001",
            source_type="webpage",
            source_name="Hartek Website",
            source_url="https://www.hartek.com/",
            title="Company Overview",
            content="Hartek operates in solar EPC.",
            content_hash="hash-001",
        ),
        EvidenceSourceCreate(
            source_key="SRC-002",
            source_type="webpage",
            source_name="Hartek Projects",
            source_url="https://www.hartek.com/projects",
            title="Project Portfolio",
            content="The company completed 25 MW of solar projects.",
            content_hash="hash-002",
        ),
    ]


@pytest.fixture
def extraction():
    return CompanyResearchExtraction(
        findings=[
            {
                "title": "Solar EPC operations",
                "finding": (
                    "The company operates in the solar EPC sector."
                ),
                "source_key": "SRC-001",
                "criterion_mappings": [
                    {
                        "criterion": "solar_epc_fit",
                        "evidence_direction": "supports",
                    }
                ],
                "evidence_quote": "operates in solar EPC",
                "confidence": "high",
            },
            {
                "title": "Completed solar projects",
                "finding": (
                    "The company completed 25 MW of solar projects."
                ),
                "source_key": "SRC-002",
                "criterion_mappings": [
                    {
                        "criterion": "epc_execution_capability",
                        "evidence_direction": "supports",
                    }
                ],
                "evidence_quote": (
                    "completed 25 MW of solar projects"
                ),
                "confidence": "high",
            },
        ]
    )


def test_persist_research_extraction(
    connection, run_data, sources, extraction
):
    result = persist_research_extraction(
        connection,
        run_data,
        sources,
        extraction,
        usage={
            "input_tokens": 1000,
            "output_tokens": 500,
            "total_tokens": 1500,
        },
    )

    assert result["status"] == "completed"
    assert result["candidate_count"] == 2
    assert result["source_count"] == 2

    run = connection.execute(
        "SELECT * FROM research_runs WHERE id = ?",
        (result["run_id"],),
    ).fetchone()

    assert run["product_id"] == "tenderiq"
    assert run["model_name"] == "test-model"
    assert run["input_tokens"] == 1000

    assert json.loads(run["config_snapshot_json"]) == (
        run_data.config_snapshot
    )

    assert json.loads(run["raw_extraction_json"]) == (
        extraction.model_dump(mode="json")
    )


def test_multiple_sources_are_resolved_correctly(
    connection, run_data, sources, extraction
):
    result = persist_research_extraction(
        connection, run_data, sources, extraction
    )

    candidates = connection.execute("""
        SELECT source_key, source_id
        FROM extraction_candidates
        WHERE run_id = ?
        ORDER BY id
    """, (result["run_id"],)).fetchall()

    assert len(candidates) == 2

    assert candidates[0]["source_key"] == "SRC-001"
    assert candidates[1]["source_key"] == "SRC-002"

    assert candidates[0]["source_id"] == (
        result["source_ids"]["SRC-001"]
    )

    assert candidates[1]["source_id"] == (
        result["source_ids"]["SRC-002"]
    )


def test_missing_source_attribution_is_preserved(
    connection, run_data, sources
):
    extraction = CompanyResearchExtraction(
        findings=[
            {
                "title": "Company location",
                "finding": "The company operates from Hyderabad.",
                "source_key": None,
                "criterion_mappings": [],
                "evidence_quote": "operates from Hyderabad",
                "confidence": "medium",
            }
        ]
    )

    result = persist_research_extraction(
        connection, run_data, sources, extraction
    )

    candidate = connection.execute("""
        SELECT *
        FROM extraction_candidates
        WHERE id = ?
    """, (result["candidate_ids"][0],)).fetchone()

    assert candidate["source_key"] is None
    assert candidate["source_id"] is None
    assert candidate["status"] == "pending"


def test_unknown_source_key_is_preserved(
    connection, run_data, sources
):
    extraction = CompanyResearchExtraction(
        findings=[
            {
                "title": "Tender participation",
                "finding": (
                    "The company participated in government tenders."
                ),
                "source_key": "SRC-999",
                "criterion_mappings": [
                    {
                        "criterion": "tender_activity",
                        "evidence_direction": "supports",
                    }
                ],
                "evidence_quote": (
                    "participated in government tenders"
                ),
                "confidence": "medium",
            }
        ]
    )

    result = persist_research_extraction(
        connection, run_data, sources, extraction
    )

    candidate = connection.execute("""
        SELECT *
        FROM extraction_candidates
        WHERE id = ?
    """, (result["candidate_ids"][0],)).fetchone()

    assert candidate["source_key"] == "SRC-999"
    assert candidate["source_id"] is None

    mapping = connection.execute("""
        SELECT *
        FROM candidate_criterion_mappings
        WHERE candidate_id = ?
    """, (candidate["id"],)).fetchone()

    assert mapping["criterion"] == "tender_activity"


def test_raw_candidate_and_criterion_mappings_are_preserved(
    connection, run_data, sources, extraction
):
    result = persist_research_extraction(
        connection, run_data, sources, extraction
    )

    candidate = connection.execute("""
        SELECT *
        FROM extraction_candidates
        WHERE id = ?
    """, (result["candidate_ids"][0],)).fetchone()

    raw_candidate = json.loads(candidate["raw_candidate_json"])

    assert raw_candidate["title"] == "Solar EPC operations"
    assert raw_candidate["source_key"] == "SRC-001"

    mappings = connection.execute("""
        SELECT *
        FROM candidate_criterion_mappings
        WHERE candidate_id = ?
    """, (candidate["id"],)).fetchall()

    assert len(mappings) == 1
    assert mappings[0]["criterion"] == "solar_epc_fit"
    assert mappings[0]["evidence_direction"] == "supports"


def test_candidate_without_source_cannot_be_promoted(
    connection, run_data, sources
):
    extraction = CompanyResearchExtraction(
        findings=[
            {
                "title": "Unattributed finding",
                "finding": "The company participates in tenders.",
                "source_key": None,
                "criterion_mappings": [],
                "evidence_quote": "participates in tenders",
            }
        ]
    )

    result = persist_research_extraction(
        connection, run_data, sources, extraction
    )

    candidate = connection.execute("""
        SELECT *
        FROM extraction_candidates
        WHERE id = ?
    """, (result["candidate_ids"][0],)).fetchone()

    assert candidate["source_id"] is None

    # Accepted research evidence requires a source_id.
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("""
            INSERT INTO research_findings (
                run_id,
                source_id,
                title,
                finding,
                evidence_quote,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            result["run_id"],
            candidate["source_id"],
            candidate["title"],
            candidate["finding"],
            candidate["evidence_quote"],
            "accepted",
        ))


def test_failed_persistence_rolls_back_entire_run(
    connection, run_data, extraction
):
    duplicate_sources = [
        EvidenceSourceCreate(
            source_key="SRC-DUPLICATE",
            source_type="webpage",
            content="First source.",
            content_hash="hash-001",
        ),
        EvidenceSourceCreate(
            source_key="SRC-DUPLICATE",
            source_type="webpage",
            content="Second source.",
            content_hash="hash-002",
        ),
    ]

    with pytest.raises(sqlite3.IntegrityError):
        persist_research_extraction(
            connection,
            run_data,
            duplicate_sources,
            extraction,
        )

    run_count = connection.execute(
        "SELECT COUNT(*) FROM research_runs"
    ).fetchone()[0]

    source_count = connection.execute(
        "SELECT COUNT(*) FROM evidence_sources"
    ).fetchone()[0]

    candidate_count = connection.execute(
        "SELECT COUNT(*) FROM extraction_candidates"
    ).fetchone()[0]

    assert run_count == 0
    assert source_count == 0
    assert candidate_count == 0



def test_research_dimensions_are_persisted(
    connection, run_data, sources
):
    extraction = CompanyResearchExtraction(
        findings=[
            {
                "title": "Company identity",
                "finding": "The company was established in 1991.",
                "source_key": "SRC-001",
                "research_dimensions": [
                    "identity",
                    "corporate_developments",
                ],
                "evidence_quote": "established in 1991",
                "confidence": "high",
            }
        ]
    )

    result = persist_research_extraction(
        connection, run_data, sources, extraction
    )

    mappings = connection.execute("""
        SELECT dimension_id
        FROM candidate_research_dimension_mappings
        WHERE candidate_id = ?
        ORDER BY dimension_id
    """, (result["candidate_ids"][0],)).fetchall()

    assert [row["dimension_id"] for row in mappings] == [
        "corporate_developments",
        "identity",
    ]