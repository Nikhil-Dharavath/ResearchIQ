
import sqlite3
from pathlib import Path

import pytest

from app.schemas.research import (
    CompanyResearchRequest,
    ResearchRequestSource,
    CompanyResearchExtraction,
)

from app.services import research_orchestration


@pytest.fixture
def connection():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")

    project_root = Path(__file__).resolve().parents[1]
    schema_path = project_root / "app" / "database" / "schema.sql"

    db.executescript(
        schema_path.read_text(encoding="utf-8")
    )

    db.execute("""
        INSERT INTO companies (
            company_name,
            industry,
            business_model
        )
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
def research_request():
    return CompanyResearchRequest(
        sources=[
            ResearchRequestSource(
                source_key="SRC-001",
                source_type="webpage",
                source_name="Hartek Website",
                source_url="https://www.hartek.com/",
                title="Company Overview",
                content="Hartek operates in solar EPC.",
                source_date=None,
            )
        ]
    )


@pytest.fixture
def extraction():
    return CompanyResearchExtraction(
        findings=[
            {
                "title": "Solar EPC operations",
                "finding": "The company operates in the solar EPC sector.",
                "source_key": "SRC-001",
                "criterion_mappings": [
                    {
                        "criterion": "solar_epc_fit",
                        "evidence_direction": "supports",
                    }
                ],
                "evidence_quote": "operates in solar EPC",
                "confidence": "high",
            }
        ]
    )



@pytest.fixture
def mock_research_pipeline(monkeypatch, extraction):
    def fake_research_company(source_material, config):
        return {
            "extraction": extraction,
            "aggregation": None,
            "evidence_errors": [],
            "is_valid": True,
            "usage": {
                "input_tokens": 100,
                "output_tokens": 50,
                "total_tokens": 150,
            },
        }

    monkeypatch.setattr(
        research_orchestration,
        "research_company",
        fake_research_company,
    )



def test_research_workflow_validates_and_promotes_candidates(
    connection,
    research_request,
    mock_research_pipeline,
    monkeypatch,
):
    execution_order = []

    def fake_validate_candidates_for_run(connection, run_id):
        execution_order.append("validation")

        candidate_ids = connection.execute(
            """
            SELECT id
            FROM extraction_candidates
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchall()

        with connection:
            attempt_number = connection.execute(
                """
                SELECT COALESCE(MAX(attempt_number), 0) + 1
                FROM validation_attempts
                WHERE run_id = ?
                """,
                (run_id,),
            ).fetchone()[0]

            cursor = connection.execute(
                """
                INSERT INTO validation_attempts (
                    run_id,
                    attempt_number,
                    status,
                    model_name,
                    prompt_version
                )
                VALUES (?, ?, 'completed', 'test-model', 'test-v1')
                """,
                (run_id, attempt_number),
            )

            attempt_id = cursor.lastrowid

            for candidate in candidate_ids:
                for validation_type in (
                    "source_attribution",
                    "quote_authenticity",
                    "semantic_entailment",
                ):
                    connection.execute(
                        """
                        INSERT INTO candidate_validation_results (
                            candidate_id,
                            attempt_id,
                            validation_type,
                            status
                        )
                        VALUES (?, ?, ?, 'passed')
                        """,
                        (candidate["id"], attempt_id, validation_type),
                    )

        return {
            "run_id": run_id,
            "candidate_count": len(candidate_ids),
            "validation_count": len(candidate_ids) * 3,
            "passed": len(candidate_ids) * 3,
            "failed": 0,
            "inconclusive": 0,
            "skipped": 0,
            "semantic_evaluation_count": len(candidate_ids),
        }

    monkeypatch.setattr(
        research_orchestration,
        "validate_candidates_for_run",
        fake_validate_candidates_for_run,
    )

    result = research_orchestration.run_company_research(
        connection=connection,
        company_id=1,
        research_request=research_request,
    )

    assert result["research_run"]["status"] == "completed"

    assert result["validation"]["candidate_count"] == 1
    assert result["validation"]["passed"] == 3

    assert result["promotion"]["candidate_count"] == 1
    assert result["promotion"]["promoted"] == 1

    assert result["qualification"] is None
    assert result["aggregation"] is None

    finding = connection.execute(
        "SELECT * FROM research_findings"
    ).fetchone()

    assert finding is not None
    assert finding["status"] == "pending"

    candidate = connection.execute(
        "SELECT * FROM extraction_candidates"
    ).fetchone()

    assert candidate["status"] == "promoted"
    assert candidate["promoted_finding_id"] == finding["id"]


def install_validation_mock(monkeypatch, status):
    def fake_validate(connection, run_id):
        candidates = connection.execute(
            """
            SELECT id FROM extraction_candidates
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchall()

        with connection:
            attempt_number = connection.execute(
                """
                SELECT COALESCE(MAX(attempt_number), 0) + 1
                FROM validation_attempts
                WHERE run_id = ?
                """,
                (run_id,),
            ).fetchone()[0]

            cursor = connection.execute(
                """
                INSERT INTO validation_attempts (
                    run_id,
                    attempt_number,
                    status,
                    model_name,
                    prompt_version
                )
                VALUES (?, ?, 'completed', 'test-model', 'test-v1')
                """,
                (run_id, attempt_number),
            )

            attempt_id = cursor.lastrowid

            for candidate in candidates:
                for validation_type in (
                    "source_attribution",
                    "quote_authenticity",
                    "semantic_entailment",
                ):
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
                            candidate["id"],
                            attempt_id,
                            validation_type,
                            status,
                        ),
                    )

        return {
            "run_id": run_id,
            "candidate_count": len(candidates),
            "validation_count": len(candidates) * 3,
            "passed": len(candidates) * 3 if status == "passed" else 0,
            "failed": len(candidates) * 3 if status == "failed" else 0,
            "inconclusive": (
                len(candidates) * 3 if status == "inconclusive" else 0
            ),
            "skipped": 0,
            "semantic_evaluation_count": len(candidates),
        }

    monkeypatch.setattr(
        research_orchestration,
        "validate_candidates_for_run",
        fake_validate,
    )


def test_failed_validation_prevents_promotion(
    connection,
    research_request,
    mock_research_pipeline,
    monkeypatch,
):
    install_validation_mock(monkeypatch, "failed")

    result = research_orchestration.run_company_research(
        connection,
        1,
        research_request,
    )

    assert result["promotion"]["rejected"] == 1
    assert result["promotion"]["promoted"] == 0

    finding_count = connection.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0]

    assert finding_count == 0



def test_inconclusive_validation_requires_human_review(
    connection,
    research_request,
    mock_research_pipeline,
    monkeypatch,
):
    install_validation_mock(monkeypatch, "inconclusive")

    result = research_orchestration.run_company_research(
        connection,
        1,
        research_request,
    )

    assert result["promotion"]["human_review_required"] == 1
    assert result["promotion"]["promoted"] == 0

    finding_count = connection.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0]

    assert finding_count == 0



def test_missing_company_raises_error(
    connection,
    research_request,
):
    with pytest.raises(
        research_orchestration.CompanyNotFoundError
    ):
        research_orchestration.run_company_research(
            connection,
            999,
            research_request,
        )




def test_validation_api_failure_preserves_persisted_research(
    connection,
    research_request,
    mock_research_pipeline,
    monkeypatch,
):
    def failing_validation(connection, run_id):
        raise RuntimeError("Simulated OpenAI API failure")

    monkeypatch.setattr(
        research_orchestration,
        "validate_candidates_for_run",
        failing_validation,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated OpenAI API failure",
    ):
        research_orchestration.run_company_research(
            connection,
            1,
            research_request,
        )

    # Research run must remain persisted.
    run_count = connection.execute(
        "SELECT COUNT(*) FROM research_runs"
    ).fetchone()[0]

    assert run_count == 1

    # Extracted candidate must remain persisted.
    candidate_count = connection.execute(
        "SELECT COUNT(*) FROM extraction_candidates"
    ).fetchone()[0]

    assert candidate_count == 1

    # No promotion should have occurred.
    finding_count = connection.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0]

    assert finding_count == 0




def test_resume_existing_research_without_reextraction(
    connection,
    research_request,
    mock_research_pipeline,
    monkeypatch,
):
    # First execution: extraction succeeds, validation fails.
    def failing_validation(connection, run_id):
        raise RuntimeError("Simulated API failure")

    monkeypatch.setattr(
        research_orchestration,
        "validate_candidates_for_run",
        failing_validation,
    )

    with pytest.raises(RuntimeError, match="Simulated API failure"):
        research_orchestration.run_company_research(
            connection,
            1,
            research_request,
        )

    # Confirm that research was persisted.
    run_count_before = connection.execute(
        "SELECT COUNT(*) FROM research_runs"
    ).fetchone()[0]

    assert run_count_before == 1

    # Replace extraction with a guard.
    # If resume attempts extraction, the test must fail.
    def unexpected_extraction(*args, **kwargs):
        raise AssertionError(
            "Resume must not execute research extraction."
        )

    monkeypatch.setattr(
        research_orchestration,
        "research_company",
        unexpected_extraction,
    )

    # Simulate successful validation on retry.
    install_validation_mock(monkeypatch, "passed")

    result = research_orchestration.validate_existing_research_run(
        connection,
        run_id=1,
    )

    assert result["run_id"] == 1
    assert result["validation"]["candidate_count"] == 1
    assert result["promotion"]["promoted"] == 1

    # No additional research run or extraction candidate was created.
    assert connection.execute(
        "SELECT COUNT(*) FROM research_runs"
    ).fetchone()[0] == 1

    assert connection.execute(
        "SELECT COUNT(*) FROM extraction_candidates"
    ).fetchone()[0] == 1

    assert connection.execute(
        "SELECT COUNT(*) FROM research_findings"
    ).fetchone()[0] == 1



def test_resume_rejects_unknown_research_run(connection):
    with pytest.raises(
        ValueError,
        match="Research run 999 was not found",
    ):
        research_orchestration.validate_existing_research_run(
            connection,
            run_id=999,
        )



def test_resume_preserves_candidates_when_validation_fails(
    connection,
    research_request,
    mock_research_pipeline,
    monkeypatch,
):
    # First create and persist a research run.
    install_validation_mock(monkeypatch, "passed")

    research_result = research_orchestration.run_company_research(
        connection,
        1,
        research_request,
    )

    run_id = research_result["research_run"]["run_id"]

    # Create another candidate to verify it remains untouched.
    # The existing candidate is already promoted.
    candidate_count_before = connection.execute(
        """
        SELECT COUNT(*)
        FROM extraction_candidates
        WHERE run_id = ?
        """,
        (run_id,),
    ).fetchone()[0]

    def failing_validation(connection, run_id):
        raise RuntimeError("Resume API failure")

    monkeypatch.setattr(
        research_orchestration,
        "validate_candidates_for_run",
        failing_validation,
    )

    with pytest.raises(RuntimeError, match="Resume API failure"):
        research_orchestration.validate_existing_research_run(
            connection,
            run_id,
        )

    candidate_count_after = connection.execute(
        """
        SELECT COUNT(*)
        FROM extraction_candidates
        WHERE run_id = ?
        """,
        (run_id,),
    ).fetchone()[0]

    assert candidate_count_after == candidate_count_before


@pytest.fixture
def product_config():
    return {
        "product_id": "tenderiq",
        "criteria": {
            "solar_epc_fit": {
                "description": "Company operates in solar EPC.",
                "weight": 20,
                "type": "weighted",
            },
        },
        "thresholds": {
            "insufficient_evidence_coverage": 50,
            "high": 70,
            "medium": 40,
        },
    }