import sqlite3
from typing import Any


_ALLOWED_STATUSES = {"accepted", "pending", "rejected"}


def _validate_status(status: str) -> None:
    if status not in _ALLOWED_STATUSES:
        raise ValueError(
            f"Invalid finding status: {status!r}. "
            f"Expected one of {sorted(_ALLOWED_STATUSES)}."
        )


def _validate_positive_id(value: int, name: str) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(f"{name} must be a positive integer.")


def _validate_pagination(limit: int, offset: int) -> None:
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
        raise ValueError("limit must be an integer between 1 and 500.")
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ValueError("offset must be a non-negative integer.")


def _finding_query(
    connection: sqlite3.Connection,
    *,
    status: str,
    company_id: int | None = None,
    dimension_id: str | None = None,
    finding_id: int | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict[str, Any]]:
    _validate_status(status)
    conditions = ["f.status = ?"]
    parameters: list[Any] = [status]

    if company_id is not None:
        _validate_positive_id(company_id, "company_id")
        conditions.append("r.company_id = ?")
        parameters.append(company_id)

    if dimension_id is not None:
        if not isinstance(dimension_id, str) or not dimension_id.strip():
            raise ValueError("dimension_id cannot be empty.")
        conditions.append("""
            EXISTS (
                SELECT 1
                FROM finding_research_dimension_mappings dm_filter
                WHERE dm_filter.finding_id = f.id
                  AND dm_filter.dimension_id = ?
            )
        """)
        parameters.append(dimension_id.strip())

    if finding_id is not None:
        _validate_positive_id(finding_id, "finding_id")
        conditions.append("f.id = ?")
        parameters.append(finding_id)

    sql = f"""
        SELECT
            f.id AS finding_id,
            f.run_id,
            r.company_id,
            co.company_name,
            f.source_id,
            f.title,
            f.finding,
            f.evidence_quote,
            f.confidence,
            f.status,
            f.created_at,
            s.source_type,
            s.source_name,
            s.source_url,
            s.title AS source_title,
            s.source_date,
            s.retrieved_at,
            c.id AS candidate_id,
            rd.decision AS human_review_decision,
            rd.rationale AS human_review_rationale,
            rd.reviewer_label,
            rd.reviewed_at
        FROM research_findings f
        JOIN research_runs r ON r.id = f.run_id
        JOIN companies co ON co.id = r.company_id
        JOIN evidence_sources s
          ON s.id = f.source_id AND s.run_id = f.run_id
        LEFT JOIN extraction_candidates c ON c.promoted_finding_id = f.id
        LEFT JOIN research_review_decisions rd ON rd.finding_id = f.id
        WHERE {" AND ".join(conditions)}
        ORDER BY f.created_at DESC, f.id DESC
    """

    if limit is not None:
        _validate_pagination(limit, offset)
        sql += " LIMIT ? OFFSET ?"
        parameters.extend([limit, offset])

    rows = connection.execute(sql, parameters).fetchall()
    results = []

    for row in rows:
        item = dict(row)
        dimension_rows = connection.execute(
            """
            SELECT dimension_id
            FROM finding_research_dimension_mappings
            WHERE finding_id = ?
            ORDER BY dimension_id
            """,
            (item["finding_id"],),
        ).fetchall()
        item["research_dimensions"] = [
            dimension["dimension_id"] for dimension in dimension_rows
        ]
        results.append(item)

    return results


def get_company_findings(
    connection: sqlite3.Connection,
    company_id: int,
    *,
    dimension_id: str | None = None,
    status: str = "accepted",
    limit: int = 100,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Retrieve company findings, optionally filtered by research dimension.

    Accepted findings are returned by default. Other statuses must be explicit.
    """
    _validate_pagination(limit, offset)
    return _finding_query(
        connection,
        company_id=company_id,
        dimension_id=dimension_id,
        status=status,
        limit=limit,
        offset=offset,
    )


def get_findings_by_dimension(
    connection: sqlite3.Connection,
    dimension_id: str,
    *,
    company_id: int | None = None,
    status: str = "accepted",
    limit: int = 100,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Retrieve findings for a dimension, optionally for one company."""
    _validate_pagination(limit, offset)
    return _finding_query(
        connection,
        company_id=company_id,
        dimension_id=dimension_id,
        status=status,
        limit=limit,
        offset=offset,
    )


def get_finding_with_evidence(
    connection: sqlite3.Connection,
    finding_id: int,
    *,
    status: str = "accepted",
) -> dict[str, Any] | None:
    """Retrieve one finding with its source provenance and review metadata."""
    results = _finding_query(
        connection,
        finding_id=finding_id,
        status=status,
    )
    return results[0] if results else None
