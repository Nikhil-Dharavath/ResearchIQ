import sqlite3


REQUIRED_VALIDATIONS = {
    "source_attribution",
    "quote_authenticity",
    "semantic_entailment",
}


def promote_candidate(
    connection: sqlite3.Connection,
    candidate_id: int,
) -> dict:
    """
    Promote one fully validated extraction candidate.

    Promotion is atomic:
    1. Verify the candidate and its latest validation results.
    2. Create a research finding.
    3. Transfer criterion and research-dimension mappings.
    4. Link the candidate to the new finding.

    Repeated promotion is idempotent.
    """

    if candidate_id <= 0:
        raise ValueError("candidate_id must be a positive integer.")

    with connection:
        # 1. Retrieve the candidate.
        candidate = connection.execute(
            """
            SELECT
                id,
                run_id,
                source_id,
                title,
                finding,
                evidence_quote,
                confidence,
                status,
                promoted_finding_id
            FROM extraction_candidates
            WHERE id = ?
            """,
            (candidate_id,),
        ).fetchone()

        if candidate is None:
            raise ValueError(
                f"Candidate {candidate_id} was not found."
            )

        # 2. Handle repeated promotion.
        if candidate["promoted_finding_id"] is not None:
            return {
                "candidate_id": candidate_id,
                "finding_id": candidate["promoted_finding_id"],
                "status": "already_promoted",
                "promoted": False,
            }

        if candidate["status"] == "promoted":
            raise RuntimeError(
                "Candidate is marked promoted but has no linked finding."
            )

        # 3. Retrieve validation results from the latest
        # completed attempt for this candidate.
        validation_rows = connection.execute(
            """
            SELECT vr.validation_type, vr.status
            FROM candidate_validation_results vr
            JOIN validation_attempts va ON va.id = vr.attempt_id
            WHERE vr.candidate_id = ?
              AND va.id = (
                  SELECT id
                  FROM validation_attempts
                  WHERE run_id = ?
                    AND status = 'completed'
                  ORDER BY attempt_number DESC
                  LIMIT 1
              )
            """,
            (
                candidate_id,
                candidate["run_id"],
            ),
        ).fetchall()

        latest_results = {
            row["validation_type"]: row["status"]
            for row in validation_rows
        }

        missing = REQUIRED_VALIDATIONS - set(latest_results)

        if missing:
            return {
                "candidate_id": candidate_id,
                "status": "validation_incomplete",
                "promoted": False,
                "missing_validations": sorted(missing),
            }

        failed = [
            validation
            for validation in REQUIRED_VALIDATIONS
            if latest_results[validation] == "failed"
        ]

        if failed:
            connection.execute(
                """
                UPDATE extraction_candidates
                SET status = 'rejected'
                WHERE id = ?
                """,
                (candidate_id,),
            )

            return {
                "candidate_id": candidate_id,
                "status": "rejected",
                "promoted": False,
                "failed_validations": sorted(failed),
            }

        inconclusive = [
            validation
            for validation in REQUIRED_VALIDATIONS
            if latest_results[validation] == "inconclusive"
        ]

        if inconclusive:
            return {
                "candidate_id": candidate_id,
                "status": "human_review_required",
                "promoted": False,
                "inconclusive_validations": sorted(inconclusive),
            }

        skipped = [
            validation
            for validation in REQUIRED_VALIDATIONS
            if latest_results[validation] != "passed"
        ]

        if skipped:
            return {
                "candidate_id": candidate_id,
                "status": "validation_incomplete",
                "promoted": False,
                "unpassed_validations": sorted(skipped),
            }

        # 4. Source ID is mandatory for a research finding.
        if candidate["source_id"] is None:
            return {
                "candidate_id": candidate_id,
                "status": "validation_incomplete",
                "promoted": False,
                "reason": "Candidate has no resolved source ID.",
            }

        # 5. Create the research finding.
        cursor = connection.execute(
            """
            INSERT INTO research_findings (
                run_id,
                source_id,
                title,
                finding,
                evidence_quote,
                confidence
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                candidate["run_id"],
                candidate["source_id"],
                candidate["title"],
                candidate["finding"],
                candidate["evidence_quote"],
                candidate["confidence"],
            ),
        )

        finding_id = cursor.lastrowid

        # 6. Transfer original criterion mappings.
        connection.execute(
            """
            INSERT INTO finding_criterion_mappings (
                finding_id,
                criterion,
                evidence_direction
            )
            SELECT
                ?,
                criterion,
                evidence_direction
            FROM candidate_criterion_mappings
            WHERE candidate_id = ?
            """,
            (finding_id, candidate_id),
        )

        # 7. Transfer research-dimension mappings.
        # Dimensions classify the finding; they do not affect
        # evidence validation or promotion eligibility.
        connection.execute(
            """
            INSERT INTO finding_research_dimension_mappings (
                finding_id,
                dimension_id
            )
            SELECT
                ?,
                dimension_id
            FROM candidate_research_dimension_mappings
            WHERE candidate_id = ?
            """,
            (finding_id, candidate_id),
        )

        # 8. Link the candidate to its promoted finding.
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

    return {
        "candidate_id": candidate_id,
        "finding_id": finding_id,
        "status": "promoted",
        "promoted": True,
    }


def promote_eligible_candidates_for_run(
    connection: sqlite3.Connection,
    run_id: int,
) -> dict:
    """
    Attempt promotion for every extraction candidate in a research run.

    Each candidate is promoted independently. One candidate's
    failure does not prevent processing the remaining candidates.
    """

    run = connection.execute(
        "SELECT id FROM research_runs WHERE id = ?",
        (run_id,),
    ).fetchone()

    if run is None:
        raise ValueError(f"Research run {run_id} was not found.")

    candidate_rows = connection.execute(
        """
        SELECT id
        FROM extraction_candidates
        WHERE run_id = ?
        ORDER BY id
        """,
        (run_id,),
    ).fetchall()

    results = []

    for row in candidate_rows:
        result = promote_candidate(
            connection=connection,
            candidate_id=row["id"],
        )
        results.append(result)

    status_counts = {
        "promoted": 0,
        "already_promoted": 0,
        "rejected": 0,
        "human_review_required": 0,
        "validation_incomplete": 0,
    }

    for result in results:
        status_counts[result["status"]] += 1

    return {
        "run_id": run_id,
        "candidate_count": len(candidate_rows),
        **status_counts,
        "results": results,
    }
