
import sqlite3

from app.schemas.evidence import (
    AcceptedEvidenceAggregationResult,
    PersistedCriterionEvidenceSummary,
    PersistedEvidenceItem,
)


def aggregate_accepted_evidence(
    connection: sqlite3.Connection,
    company_id: int,
    product_id: str,
    config: dict,
) -> AcceptedEvidenceAggregationResult:

    criteria = config["criteria"]

    evidence_buckets = {
        criterion: {
            "supports": [],
            "contradicts": [],
        }
        for criterion in criteria
    }

    rows = connection.execute(
        """
        SELECT
            rf.id AS finding_id,
            fcm.criterion,
            fcm.evidence_direction,
            rf.evidence_quote,
            es.source_name,
            es.source_url

        FROM research_findings AS rf

        INNER JOIN research_runs AS rr
            ON rr.id = rf.run_id

        INNER JOIN finding_criterion_mappings AS fcm
            ON fcm.finding_id = rf.id

        INNER JOIN evidence_sources AS es
            ON es.id = rf.source_id
            AND es.run_id = rf.run_id

        WHERE
            rf.status = 'accepted'
            AND rr.company_id = ?
            AND rr.product_id = ?

        ORDER BY
            fcm.criterion,
            rf.id
        """,
        (company_id, product_id),
    ).fetchall()

    for row in rows:
        criterion = row["criterion"]
        direction = row["evidence_direction"]

        if criterion not in evidence_buckets:
            raise ValueError(
                f"Unknown criterion '{criterion}' "
                f"for product '{product_id}'."
            )

        evidence_item = PersistedEvidenceItem(
            finding_id=row["finding_id"],
            evidence_direction=direction,
            evidence_quote=row["evidence_quote"],
            source_name=row["source_name"],
            source_url=row["source_url"],
        )

        evidence_buckets[criterion][direction].append(
            evidence_item
        )

    summaries = []

    for criterion in criteria:
        supporting = evidence_buckets[criterion]["supports"]
        contradictory = evidence_buckets[criterion]["contradicts"]

        if supporting and contradictory:
            evidence_state = "mixed"
        elif supporting:
            evidence_state = "supports"
        elif contradictory:
            evidence_state = "contradicts"
        else:
            evidence_state = "no_evidence"

        summaries.append(
            PersistedCriterionEvidenceSummary(
                criterion=criterion,
                evidence_state=evidence_state,
                supporting_evidence=supporting,
                contradictory_evidence=contradictory,
            )
        )

    return AcceptedEvidenceAggregationResult(
        company_id=company_id,
        product_id=product_id,
        criteria=summaries,
    )
