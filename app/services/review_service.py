
REQUIRED_VALIDATIONS = {
    "source_attribution",
    "quote_authenticity",
    "semantic_entailment",
}


def _get_candidate(connection, candidate_id):
    return connection.execute(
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


def _get_latest_validation_statuses(connection, run_id, candidate_id):
    attempt = connection.execute(
        """
        SELECT id
        FROM validation_attempts
        WHERE run_id = ?
          AND status = 'completed'
        ORDER BY attempt_number DESC, id DESC
        LIMIT 1
        """,
        (run_id,),
    ).fetchone()

    if attempt is None:
        raise ValueError("No completed validation attempt exists.")

    rows = connection.execute(
        """
        SELECT validation_type, status
        FROM candidate_validation_results
        WHERE candidate_id = ?
          AND attempt_id = ?
        """,
        (candidate_id, attempt["id"]),
    ).fetchall()

    statuses = {
        row["validation_type"]: row["status"]
        for row in rows
    }

    missing = REQUIRED_VALIDATIONS - statuses.keys()

    if missing:
        raise ValueError(
            f"Candidate validation results are incomplete. Missing: {sorted(missing)}"
        )

    failed = [
        validation
        for validation in REQUIRED_VALIDATIONS
        if statuses[validation] == "failed"
    ]

    if failed:
        raise ValueError(
            f"Human review cannot override failed validation: {sorted(failed)}"
        )

    invalid = [
        validation
        for validation in REQUIRED_VALIDATIONS
        if statuses[validation] not in {"passed", "inconclusive"}
    ]

    if invalid:
        raise ValueError(
            f"Validation contains unresolved statuses: {sorted(invalid)}"
        )

    return {
        validation: statuses[validation]
        for validation in REQUIRED_VALIDATIONS
    }


def _transfer_criterion_mappings(connection, candidate_id, finding_id):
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


def _transfer_research_dimension_mappings(connection, candidate_id, finding_id):
    """Copy the candidate's research dimensions onto its accepted finding."""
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


def _create_accepted_finding(connection, candidate):
    if candidate["source_id"] is None:
        raise ValueError(
            "Cannot accept candidate without a resolved source."
        )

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
        VALUES (?, ?, ?, ?, ?, ?, 'accepted')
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

    _transfer_criterion_mappings(
        connection,
        candidate["id"],
        finding_id,
    )
    _transfer_research_dimension_mappings(
        connection,
        candidate["id"],
        finding_id,
    )

    connection.execute(
        """
        UPDATE extraction_candidates
        SET
            status = 'promoted',
            promoted_finding_id = ?
        WHERE id = ?
        """,
        (finding_id, candidate["id"]),
    )

    return finding_id


def review_candidate(
    connection,
    candidate_id,
    decision,
    rationale,
    reviewer_label,
    reviewer_id=None,
):
    if not isinstance(candidate_id, int) or candidate_id <= 0:
        raise ValueError("candidate_id must be a positive integer.")

    if decision not in {"accepted", "rejected"}:
        raise ValueError("Invalid review decision.")

    if not isinstance(rationale, str) or not rationale.strip():
        raise ValueError("Review rationale cannot be empty.")

    if not isinstance(reviewer_label, str) or not reviewer_label.strip():
        raise ValueError("A reviewer label cannot be empty.")

    with connection:
        candidate = _get_candidate(connection, candidate_id)

        if candidate is None:
            raise ValueError(f"Candidate {candidate_id} not found.")

        existing_review = connection.execute(
            """
            SELECT id
            FROM research_review_decisions
            WHERE candidate_id = ?
            LIMIT 1
            """,
            (candidate_id,),
        ).fetchone()

        if existing_review is not None:
            raise ValueError(
                "A review decision already exists for this candidate."
            )

        validation_statuses = _get_latest_validation_statuses(
            connection,
            candidate["run_id"],
            candidate_id,
        )

        finding_id = None

        if candidate["promoted_finding_id"] is not None:
            finding = connection.execute(
                """
                SELECT id, status
                FROM research_findings
                WHERE id = ?
                """,
                (candidate["promoted_finding_id"],),
            ).fetchone()

            if finding is None:
                raise ValueError("Promoted finding could not be found.")

            if finding["status"] != "pending":
                raise ValueError("Finding is not awaiting human review.")

            finding_id = finding["id"]

            connection.execute(
                """
                UPDATE research_findings
                SET status = ?
                WHERE id = ?
                """,
                (decision, finding_id),
            )

        else:
            if candidate["status"] != "pending":
                raise ValueError(
                    "Candidate is not eligible for human review."
                )

            if "inconclusive" not in validation_statuses.values():
                raise ValueError(
                    "Candidate has no inconclusive validation requiring review."
                )

            if decision == "accepted":
                finding_id = _create_accepted_finding(
                    connection,
                    candidate,
                )
            else:
                connection.execute(
                    """
                    UPDATE extraction_candidates
                    SET status = 'rejected'
                    WHERE id = ?
                    """,
                    (candidate_id,),
                )

        connection.execute(
            """
            INSERT INTO research_review_decisions (
                candidate_id,
                finding_id,
                decision,
                rationale,
                reviewer_id,
                reviewer_label
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                candidate_id,
                finding_id,
                decision,
                rationale.strip(),
                reviewer_id,
                reviewer_label.strip(),
            ),
        )

        return {
            "candidate_id": candidate_id,
            "finding_id": finding_id,
            "decision": decision,
            "status": decision,
        }


def get_pending_review_queue(connection):
    """
    Return eligible inconclusive candidates and pending findings.

    A candidate is eligible when its latest completed attempt contains
    all required validations, none failed, and at least one is inconclusive.

    A pending finding is eligible when its candidate's latest completed
    attempt contains all required validations as passed.
    """

    candidate_rows = connection.execute(
        """
        SELECT
            'candidate' AS review_type,
            c.id AS candidate_id,
            NULL AS finding_id,
            c.run_id,
            r.company_id,
            co.company_name,
            c.source_id,
            s.source_name,
            s.source_url,
            c.title,
            c.finding,
            c.evidence_quote,
            c.confidence,
            c.status AS candidate_status,
            NULL AS finding_status,
            c.created_at
        FROM extraction_candidates c
        JOIN research_runs r
            ON r.id = c.run_id
        JOIN companies co
            ON co.id = r.company_id
        LEFT JOIN evidence_sources s
            ON s.id = c.source_id
            AND s.run_id = c.run_id
        WHERE c.status = 'pending'
          AND c.promoted_finding_id IS NULL
        """
    ).fetchall()

    finding_rows = connection.execute(
        """
        SELECT
            'finding' AS review_type,
            c.id AS candidate_id,
            f.id AS finding_id,
            f.run_id,
            r.company_id,
            co.company_name,
            f.source_id,
            s.source_name,
            s.source_url,
            f.title,
            f.finding,
            f.evidence_quote,
            f.confidence,
            c.status AS candidate_status,
            f.status AS finding_status,
            f.created_at
        FROM research_findings f
        JOIN extraction_candidates c
            ON c.promoted_finding_id = f.id
        JOIN research_runs r
            ON r.id = f.run_id
        JOIN companies co
            ON co.id = r.company_id
        JOIN evidence_sources s
            ON s.id = f.source_id
            AND s.run_id = f.run_id
        WHERE f.status = 'pending'
          AND c.status = 'promoted'
        """
    ).fetchall()

    items = []

    for row in candidate_rows:
        try:
            statuses = _get_latest_validation_statuses(
                connection,
                row["run_id"],
                row["candidate_id"],
            )
        except ValueError:
            continue

        if "inconclusive" not in statuses.values():
            continue

        items.append({
            **dict(row),
            "validation_statuses": statuses,
        })

    for row in finding_rows:
        try:
            statuses = _get_latest_validation_statuses(
                connection,
                row["run_id"],
                row["candidate_id"],
            )
        except ValueError:
            continue

        if not all(
            status == "passed"
            for status in statuses.values()
        ):
            continue

        items.append({
            **dict(row),
            "validation_statuses": statuses,
        })

    items.sort(
        key=lambda item: item["created_at"] or "",
        reverse=True,
    )

    return {
        "items": items,
        "total": len(items),
    }
