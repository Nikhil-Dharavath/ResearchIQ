import json
import sqlite3

from app.schemas.research import (
    ResearchRunCreate,
    EvidenceSourceCreate,
    CompanyResearchExtraction,
)


def persist_research_extraction(
    connection: sqlite3.Connection,
    run_data: ResearchRunCreate,
    sources: list[EvidenceSourceCreate],
    extraction: CompanyResearchExtraction,
    usage: dict | None = None,
) -> dict:
    """
    Persist a complete research execution and its raw extraction.

    All database writes occur in one transaction.

    Every extracted finding is preserved as an extraction candidate,
    including candidates with missing or unresolved source attribution.
    """

    usage = usage or {}

    config_json = json.dumps(
        run_data.config_snapshot,
        ensure_ascii=False,
        sort_keys=True,
    )

    extraction_json = extraction.model_dump_json()

    source_ids = {}
    candidate_ids = []

    try:
        with connection:

            # ------------------------------------------------
            # 1. Create research run
            # ------------------------------------------------

            cursor = connection.execute("""
                INSERT INTO research_runs (
                    company_id,
                    product_id,
                    config_snapshot_json,
                    config_hash,
                    model_name,
                    prompt_version,
                    status,
                    raw_extraction_json,
                    input_tokens,
                    output_tokens,
                    total_tokens,
                    completed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
            """, (
                run_data.company_id,
                run_data.product_id,
                config_json,
                run_data.config_hash,
                run_data.model_name,
                run_data.prompt_version,
                "pending",
                extraction_json,
                usage.get("input_tokens"),
                usage.get("output_tokens"),
                usage.get("total_tokens"),
            ))

            run_id = cursor.lastrowid

            # ------------------------------------------------
            # 2. Save evidence sources
            # ------------------------------------------------

            for source in sources:

                source_data = source.model_dump(mode="json")

                # A source must belong to the run being created.
                source_key = source_data["source_key"]

                cursor = connection.execute("""
                    INSERT INTO evidence_sources (
                        run_id,
                        source_key,
                        source_type,
                        source_name,
                        source_url,
                        title,
                        content,
                        content_hash,
                        source_date
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    run_id,
                    source_key,
                    source_data["source_type"],
                    source_data.get("source_name"),
                    source_data.get("source_url"),
                    source_data.get("title"),
                    source_data["content"],
                    source_data["content_hash"],
                    source_data.get("source_date"),
                ))

                source_ids[source_key] = cursor.lastrowid

            # ------------------------------------------------
            # 3. Save every extraction candidate
            # ------------------------------------------------

            for finding in extraction.findings:

                source_key = finding.source_key

                # Preserve unresolved source attribution.
                # The candidate remains persistable even if
                # the source key is missing or unknown.
                source_id = source_ids.get(source_key)

                raw_candidate_json = finding.model_dump_json()

                cursor = connection.execute("""
                    INSERT INTO extraction_candidates (
                        run_id,
                        source_key,
                        source_id,
                        raw_candidate_json,
                        title,
                        finding,
                        evidence_quote,
                        confidence,
                        status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    run_id,
                    source_key,
                    source_id,
                    raw_candidate_json,
                    finding.title,
                    finding.finding,
                    finding.evidence_quote,
                    finding.confidence,
                    "pending",
                ))

                candidate_id = cursor.lastrowid
                candidate_ids.append(candidate_id)

                # --------------------------------------------
                # 4. Save original criterion mappings
                # --------------------------------------------

                for mapping in finding.criterion_mappings:

                    connection.execute("""
                        INSERT INTO candidate_criterion_mappings (
                            candidate_id,
                            criterion,
                            evidence_direction
                        )
                        VALUES (?, ?, ?)
                    """, (
                        candidate_id,
                        mapping.criterion,
                        mapping.evidence_direction,
                    ))

                # --------------------------------------------
                # 5. Save research dimension mappings
                # --------------------------------------------

                for dimension_id in finding.research_dimensions:
                    connection.execute("""
                        INSERT INTO candidate_research_dimension_mappings (
                            candidate_id,
                            dimension_id
                        )
                        VALUES (?, ?)
                    """, (
                        candidate_id,
                        dimension_id,
                    ))

            # 6. Mark run completed
            connection.execute("""
            UPDATE research_runs
            SET status = ?, completed_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """, ("completed", run_id))
        return {
            "run_id": run_id,
            "candidate_ids": candidate_ids,
            "source_ids": source_ids,
            "candidate_count": len(candidate_ids),
            "source_count": len(source_ids),
            "status": "completed",
        }

    except Exception:
        # The connection context manager rolls back
        # the transaction when an exception occurs.
        raise
