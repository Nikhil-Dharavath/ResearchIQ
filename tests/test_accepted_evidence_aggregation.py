from app.services.qualification_adapter import (
    build_qualification_request,
)

from app.services.qualification_service import qualify_company

from app.services.accepted_evidence_aggregation import (
    aggregate_accepted_evidence,
)

import sqlite3
from pathlib import Path

import pytest

from app.configurations.tenderiq import TENDERIQ_QUALIFICATION_CONFIG


@pytest.fixture
def db():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    project_root = Path(__file__).resolve().parents[1]
    schema_path = project_root / "app" / "database" / "schema.sql"

    connection.executescript(
        schema_path.read_text(encoding="utf-8")
    )

    # Two companies to test company isolation.
    connection.executemany(
        "INSERT INTO companies (company_name) VALUES (?)",
        [("Company A",), ("Company B",)],
    )

    # Two products to test product isolation.
    runs = [
        (1, 1, "tenderiq"),
        (2, 1, "other_product"),
        (3, 2, "tenderiq"),
    ]

    for run_id, company_id, product_id in runs:
        connection.execute(
            """
            INSERT INTO research_runs (
                id, company_id, product_id,
                config_snapshot_json, config_hash, model_name
            )
            VALUES (?, ?, ?, '{}', 'test-hash', 'test-model')
            """,
            (run_id, company_id, product_id),
        )

    connection.commit()

    yield connection

    connection.close()


def create_source(
    db,
    run_id,
    source_key,
    source_name,
    source_url,
):
    cursor = db.execute(
        """
        INSERT INTO evidence_sources (
            run_id, source_key, source_type,
            source_name, source_url,
            content, content_hash
        )
        VALUES (?, ?, 'webpage', ?, ?, 'Test source content', 'test-hash')
        """,
        (run_id, source_key, source_name, source_url),
    )

    return cursor.lastrowid


def create_finding(
    db,
    run_id,
    source_id,
    title,
    finding,
    quote,
    status,
    mappings,
):
    cursor = db.execute(
        """
        INSERT INTO research_findings (
            run_id, source_id, title,
            finding, evidence_quote, confidence, status
        )
        VALUES (?, ?, ?, ?, ?, 'high', ?)
        """,
        (run_id, source_id, title, finding, quote, status),
    )

    finding_id = cursor.lastrowid

    for criterion, direction in mappings:
        db.execute(
            """
            INSERT INTO finding_criterion_mappings (
                finding_id, criterion, evidence_direction
            )
            VALUES (?, ?, ?)
            """,
            (finding_id, criterion, direction),
        )

    return finding_id



def aggregate(db, company_id=1, product_id="tenderiq"):
    return aggregate_accepted_evidence(
        connection=db,
        company_id=company_id,
        product_id=product_id,
        config=TENDERIQ_QUALIFICATION_CONFIG,
    )

def get_criterion(result, criterion):
    return next(
        item for item in result.criteria
        if item.criterion == criterion
    )


def test_only_accepted_findings_are_aggregated(db):
    source_id = create_source(
        db, 1, "SRC-001", "Annual Report",
        "https://example.com/annual-report",
    )

    accepted_id = create_finding(
        db, 1, source_id,
        "Accepted project",
        "Company completed 25 MW of solar projects.",
        "Completed 25 MW of solar projects.",
        "accepted",
        [("solar_epc_fit", "supports")],
    )

    create_finding(
        db, 1, source_id,
        "Pending project",
        "Company has another solar project.",
        "Pending project evidence.",
        "pending",
        [("solar_epc_fit", "contradicts")],
    )

    create_finding(
        db, 1, source_id,
        "Rejected project",
        "Company has limited solar experience.",
        "Rejected project evidence.",
        "rejected",
        [("solar_epc_fit", "contradicts")],
    )

    result = aggregate(db)
    summary = get_criterion(result, "solar_epc_fit")

    assert summary.evidence_state == "supports"
    assert len(summary.supporting_evidence) == 1
    assert summary.supporting_evidence[0].finding_id == accepted_id
    assert summary.contradictory_evidence == []


def test_accepted_conflicting_findings_produce_mixed_state(db):
    source_id = create_source(
        db, 1, "SRC-001", "Annual Report",
        "https://example.com/annual-report",
    )

    create_finding(
        db, 1, source_id,
        "Supporting evidence",
        "Company completed 25 MW of solar projects.",
        "Completed 25 MW of solar projects.",
        "accepted",
        [("epc_execution_capability", "supports")],
    )

    create_finding(
        db, 1, source_id,
        "Contradictory evidence",
        "Company has limited large-project experience.",
        "No projects above 5 MW have been executed.",
        "accepted",
        [("epc_execution_capability", "contradicts")],
    )

    result = aggregate(db)
    summary = get_criterion(result, "epc_execution_capability")

    assert summary.evidence_state == "mixed"
    assert len(summary.supporting_evidence) == 1
    assert len(summary.contradictory_evidence) == 1


def test_evidence_provenance_is_preserved(db):
    source_id = create_source(
        db, 1, "SRC-001",
        "Ministry of New and Renewable Energy",
        "https://example.com/mnre-report",
    )

    finding_id = create_finding(
        db, 1, source_id,
        "Solar project execution",
        "Company completed 25 MW of solar projects.",
        "The company completed 25 MW of solar projects.",
        "accepted",
        [("solar_epc_fit", "supports")],
    )

    result = aggregate(db)
    evidence = get_criterion(
        result, "solar_epc_fit"
    ).supporting_evidence[0]

    assert evidence.finding_id == finding_id
    assert evidence.evidence_quote == (
        "The company completed 25 MW of solar projects."
    )
    assert evidence.source_name == (
        "Ministry of New and Renewable Energy"
    )
    assert evidence.source_url == "https://example.com/mnre-report"


def test_company_and_product_evidence_are_isolated(db):
    source_a = create_source(
        db, 1, "SRC-A", "Company A", "https://example.com/a"
    )
    source_other_product = create_source(
        db, 2, "SRC-B", "Other Product", "https://example.com/b"
    )
    source_other_company = create_source(
        db, 3, "SRC-C", "Company B", "https://example.com/c"
    )

    create_finding(
        db, 1, source_a,
        "Company A evidence",
        "Company A participates in tenders.",
        "Company A tender evidence.",
        "accepted",
        [("tender_activity", "supports")],
    )

    create_finding(
        db, 2, source_other_product,
        "Other product evidence",
        "Other product has tender evidence.",
        "Other product tender evidence.",
        "accepted",
        [("tender_activity", "contradicts")],
    )

    create_finding(
        db, 3, source_other_company,
        "Company B evidence",
        "Company B participates in tenders.",
        "Company B tender evidence.",
        "accepted",
        [("tender_activity", "contradicts")],
    )

    result = aggregate(db, company_id=1)
    summary = get_criterion(result, "tender_activity")

    assert summary.evidence_state == "supports"
    assert len(summary.supporting_evidence) == 1
    assert summary.contradictory_evidence == []


def test_no_accepted_evidence_returns_no_evidence(db):
    source_id = create_source(
        db, 1, "SRC-001", "Annual Report",
        "https://example.com/annual-report",
    )

    create_finding(
        db, 1, source_id,
        "Pending evidence",
        "Company participates in tenders.",
        "Pending tender evidence.",
        "pending",
        [("tender_activity", "supports")],
    )

    result = aggregate(db)
    summary = get_criterion(result, "tender_activity")

    assert summary.evidence_state == "no_evidence"
    assert summary.supporting_evidence == []
    assert summary.contradictory_evidence == []



def test_accepted_evidence_flows_through_complete_qualification_pipeline(db):
    # --------------------------------------------------
    # 1. Create source material
    # --------------------------------------------------

    source_id = create_source(
        db,
        1,
        "SRC-INTEGRATION",
        "Official Company Report",
        "https://example.com/company-report",
    )

    # --------------------------------------------------
    # 2. Solar EPC fit:
    #    Accepted support + pending/rejected contradictions
    # --------------------------------------------------

    accepted_support_id = create_finding(
        db, 1, source_id,
        "Completed solar projects",
        "Company completed 25 MW of solar projects.",
        "Completed 25 MW of solar projects.",
        "accepted",
        [("solar_epc_fit", "supports")],
    )

    create_finding(
        db, 1, source_id,
        "Pending contradictory evidence",
        "Company has limited solar experience.",
        "Pending evidence of limited solar experience.",
        "pending",
        [("solar_epc_fit", "contradicts")],
    )

    create_finding(
        db, 1, source_id,
        "Rejected contradictory evidence",
        "Company has no solar experience.",
        "Rejected evidence of no solar experience.",
        "rejected",
        [("solar_epc_fit", "contradicts")],
    )

    # --------------------------------------------------
    # 3. EPC execution:
    #    Accepted supporting and contradictory evidence
    # --------------------------------------------------

    accepted_epc_support_id = create_finding(
        db, 1, source_id,
        "Large project execution",
        "Company completed a 25 MW project.",
        "Completed a 25 MW project.",
        "accepted",
        [("epc_execution_capability", "supports")],
    )

    accepted_epc_contradiction_id = create_finding(
        db, 1, source_id,
        "Execution limitation",
        "Company has limited large-project experience.",
        "No projects above 5 MW have been executed.",
        "accepted",
        [("epc_execution_capability", "contradicts")],
    )

    # --------------------------------------------------
    # 4. Run persisted accepted-evidence aggregation
    # --------------------------------------------------

    aggregation = aggregate(db)

    # --------------------------------------------------
    # 5. Adapt evidence into a qualification request
    # --------------------------------------------------

    qualification_request = build_qualification_request(
        company_id=1,
        aggregation=aggregation,
        config=TENDERIQ_QUALIFICATION_CONFIG,
    )

    # --------------------------------------------------
    # 6. Calculate qualification
    # --------------------------------------------------

    result = qualify_company(
        request=qualification_request,
        config=TENDERIQ_QUALIFICATION_CONFIG,
    )

    # --------------------------------------------------
    # 7. Verify final criterion assessments
    # --------------------------------------------------

    def get_score(criterion):
        return next(
            item for item in result.criteria
            if item.criterion == criterion
        )

    solar_score = get_score("solar_epc_fit")
    epc_score = get_score("epc_execution_capability")
    tender_score = get_score("tender_activity")

    # Pending and rejected evidence must not affect qualification.
    assert solar_score.status == "supported"
    assert solar_score.points_awarded == 20
    assert len(solar_score.evidence_items) == 1
    assert solar_score.evidence_items[0].finding_id == (
        accepted_support_id
    )

    # Accepted supporting and contradictory evidence must produce mixed.
    assert epc_score.status == "mixed"
    assert epc_score.points_awarded == 0
    assert len(epc_score.evidence_items) == 2

    epc_finding_ids = {
        item.finding_id for item in epc_score.evidence_items
    }

    assert epc_finding_ids == {
        accepted_epc_support_id,
        accepted_epc_contradiction_id,
    }

    # No accepted evidence must remain unknown.
    assert tender_score.status == "unknown"
    assert tender_score.points_awarded == 0
    assert tender_score.evidence_items == []

    # --------------------------------------------------
    # 8. Verify overall qualification output
    # --------------------------------------------------

    assert result.company_id == 1
    assert result.total_score == 20
    assert result.maximum_assessed_score == 30
    assert result.evidence_coverage == 33.33
