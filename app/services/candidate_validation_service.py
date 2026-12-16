
import json
import sqlite3
from types import SimpleNamespace
from typing import Any

from app.ai.candidate_validation import validate_candidate_provenance
from app.ai.semantic_entailment import (
    PROMPT_VERSION,
    evaluate_semantic_entailment,
)


def validate_candidates_for_run(
    connection: sqlite3.Connection,
    run_id: int,
    *,
    evaluator_client: Any = None,
    evaluator_model: str | None = None,
) -> dict:
    """
    Validate all extraction candidates belonging to a research run.

    Each execution creates one validation attempt.

    Validation sequence:
    1. Source attribution
    2. Quote authenticity
    3. Semantic entailment

    Results are persisted only when the complete execution succeeds.
    Operational failures mark the attempt as failed and propagate.
    """

    # 1. Confirm that the research run exists.
    run = connection.execute(
        "SELECT id FROM research_runs WHERE id = ?",
        (run_id,),
    ).fetchone()

    if run is None:
        raise ValueError(f"Research run {run_id} was not found.")

    # 2. Create a new validation attempt.
    connection.execute("BEGIN IMMEDIATE")

    try:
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
            VALUES (?, ?, 'running', ?, ?)
            """,
            (
                run_id,
                attempt_number,
                evaluator_model,
                PROMPT_VERSION,
            ),
        )

        attempt_id = cursor.lastrowid
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    try:
        # 3. Retrieve candidates belonging to this run.
        candidates = connection.execute(
            """
            SELECT
                id,
                source_key,
                source_id,
                title,
                finding,
                evidence_quote
            FROM extraction_candidates
            WHERE run_id = ?
            ORDER BY id
            """
            ,
            (run_id,),
        ).fetchall()

        # 4. Retrieve original source documents.
        source_rows = connection.execute(
            """
            SELECT
                id,
                source_key,
                content,
                title,
                source_url
            FROM evidence_sources
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchall()

        sources_by_key = {
            row["source_key"]: row["content"]
            for row in source_rows
        }

        source_rows_by_key = {
            row["source_key"]: row
            for row in source_rows
        }

        all_results = []

        # 5. Validate each candidate.
        for row in candidates:
            candidate = SimpleNamespace(
                source_key=row["source_key"],
                source_id=row["source_id"],
                evidence_quote=row["evidence_quote"],
            )

            results = validate_candidate_provenance(
                candidate,
                sources_by_key,
            )

            results_by_type = {
                result["validation_type"]: result
                for result in results
            }

            attribution = results_by_type["source_attribution"]
            quote_validation = results_by_type["quote_authenticity"]

            source = source_rows_by_key.get(candidate.source_key)

            # Verify database source ID consistency.
            if (
                attribution["status"] == "passed"
                and (
                    source is None
                    or candidate.source_id != source["id"]
                )
            ):
                attribution["status"] = "failed"
                attribution["message"] = (
                    "Candidate source ID does not match "
                    "the source resolved from its source key."
                )

                attribution["details"]["expected_source_id"] = (
                    source["id"] if source else None
                )
                attribution["details"]["actual_source_id"] = (
                    candidate.source_id
                )

                quote_validation["status"] = "skipped"
                quote_validation["message"] = (
                    "Quote validation skipped because database "
                    "source attribution failed."
                )
                quote_validation["details"] = {}

            all_results.append((row["id"], attribution))
            all_results.append((row["id"], quote_validation))

            # Semantic evaluation only runs when prerequisites pass.
            if (
                attribution["status"] == "passed"
                and quote_validation["status"] == "passed"
            ):
                if evaluator_client is None or evaluator_model is None:
                    from app.ai.client import client, MODEL

                    if evaluator_client is None:
                        evaluator_client = client

                    if evaluator_model is None:
                        evaluator_model = MODEL

                        # Record the resolved model in the attempt.
                        with connection:
                            connection.execute(
                                """
                                UPDATE validation_attempts
                                SET model_name = ?
                                WHERE id = ?
                                """,
                                (evaluator_model, attempt_id),
                            )

                semantic_result = evaluate_semantic_entailment(
                    candidate_id=row["id"],
                    finding=row["finding"],
                    evidence_quote=row["evidence_quote"],
                    source_content=source["content"],
                    source_title=source["title"],
                    source_url=source["source_url"],
                    client=evaluator_client,
                    model=evaluator_model,
                )

                semantic_details = {
                    key: value
                    for key, value in semantic_result.items()
                    if key not in {
                        "candidate_id",
                        "validation_type",
                        "status",
                    }
                }

                semantic_validation = {
                    "validation_type": "semantic_entailment",
                    "status": semantic_result["status"],
                    "message": semantic_result["reasoning"],
                    "details": semantic_details,
                }

            else:
                semantic_validation = {
                    "validation_type": "semantic_entailment",
                    "status": "skipped",
                    "message": (
                        "Semantic evaluation skipped because "
                        "source attribution or quote authenticity "
                        "did not pass."
                    ),
                    "details": {
                        "attribution_status": attribution["status"],
                        "quote_authenticity_status": (
                            quote_validation["status"]
                        ),
                    },
                }

            all_results.append((row["id"], semantic_validation))

        # 6. Persist all results and complete the attempt atomically.
        status_counts = {
            "passed": 0,
            "failed": 0,
            "inconclusive": 0,
            "skipped": 0,
            "warning": 0,
        }

        semantic_evaluation_count = 0

        with connection:
            for candidate_id, result in all_results:
                connection.execute(
                    """
                    INSERT INTO candidate_validation_results (
                        candidate_id,
                        attempt_id,
                        validation_type,
                        status,
                        result_details_json,
                        message
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        candidate_id,
                        attempt_id,
                        result["validation_type"],
                        result["status"],
                        json.dumps(
                            result["details"],
                            ensure_ascii=False,
                        ),
                        result["message"],
                    ),
                )

                status_counts[result["status"]] += 1

                if (
                    result["validation_type"] == "semantic_entailment"
                    and result["status"] != "skipped"
                ):
                    semantic_evaluation_count += 1

            connection.execute(
                """
                UPDATE validation_attempts
                SET status = 'completed',
                    completed_at = CURRENT_TIMESTAMP,
                    error_message = NULL
                WHERE id = ?
                """,
                (attempt_id,),
            )

    except Exception as exc:
        # 7. Record operational failure without retaining partial results.
        with connection:
            connection.execute(
                """
                UPDATE validation_attempts
                SET status = 'failed',
                    completed_at = CURRENT_TIMESTAMP,
                    error_message = ?
                WHERE id = ?
                """,
                (str(exc), attempt_id),
            )

        raise

    return {
        "run_id": run_id,
        "attempt_id": attempt_id,
        "attempt_number": attempt_number,
        "attempt_status": "completed",
        "candidate_count": len(candidates),
        "validation_count": len(all_results),
        "passed": status_counts["passed"],
        "failed": status_counts["failed"],
        "inconclusive": status_counts["inconclusive"],
        "skipped": status_counts["skipped"],
        "semantic_evaluation_count": semantic_evaluation_count,
    }
