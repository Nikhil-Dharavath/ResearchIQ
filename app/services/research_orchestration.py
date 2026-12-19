
import hashlib
import json
import sqlite3

from app.ai.client import MODEL
from app.ai.research_pipeline import research_company
from app.configurations.defence_indigenisation import (
    DEFENCE_INDIGENISATION_CONFIG,
)
from app.schemas.research import (
    CompanyResearchRequest,
    EvidenceSourceCreate,
    ResearchRunCreate,
)
from app.services import company_service
from app.services.research_service import persist_research_extraction
from app.services.candidate_validation_service import (
    validate_candidates_for_run,
)
from app.services.promotion_service import (
    promote_eligible_candidates_for_run,
)


PROMPT_VERSION = "product-research-v1"


class CompanyNotFoundError(Exception):
    pass


def _validate_product_config(product_config: dict) -> None:
    """Validate the configuration required for product-specific research."""

    if not isinstance(product_config, dict):
        raise ValueError("product_config must be a dictionary.")

    product_id = product_config.get("product_id")
    criteria = product_config.get("criteria")

    if not isinstance(product_id, str) or not product_id.strip():
        raise ValueError(
            "product_config must contain a valid product_id."
        )

    if not isinstance(criteria, dict) or not criteria:
        raise ValueError(
            "product_config must contain non-empty qualification criteria."
        )

    for criterion, details in criteria.items():
        if (
            not isinstance(criterion, str)
            or not isinstance(details, dict)
            or not isinstance(details.get("description"), str)
            or not details["description"].strip()
        ):
            raise ValueError(
                f"Invalid configuration for criterion: {criterion}"
            )


def run_company_research(
    connection: sqlite3.Connection,
    company_id: int,
    research_request: CompanyResearchRequest,
    product_config: dict | None = None,
) -> dict:
    """
    Orchestrate company research using a supplied product configuration.

    If no configuration is supplied, the defence indigenisation
    configuration is used.

    Qualification remains deferred until findings are reviewed
    and explicitly accepted.
    """

    # 1. Retrieve company.
    company = company_service.get_company_by_id(
        connection,
        company_id,
    )

    if company is None:
        raise CompanyNotFoundError(
            f"Company with ID {company_id} was not found."
        )

    # 2. Resolve and validate product configuration.
    config = (
        product_config
        if product_config is not None
        else DEFENCE_INDIGENISATION_CONFIG
    )

    _validate_product_config(config)

    # 3. Prepare source records and calculate content hashes.
    evidence_sources = []

    for source in research_request.sources:
        content_hash = hashlib.sha256(
            source.content.encode("utf-8")
        ).hexdigest()

        evidence_sources.append(
            EvidenceSourceCreate(
                source_key=source.source_key,
                source_type=source.source_type,
                source_name=source.source_name,
                source_url=source.source_url,
                title=source.title,
                content=source.content,
                content_hash=content_hash,
                source_date=source.source_date,
            )
        )

    # 4. Prepare combined, source-labelled material for the LLM.
    source_sections = []

    for source in research_request.sources:
        section = f"""
SOURCE KEY: {source.source_key}
SOURCE NAME: {source.source_name or "Unknown"}
SOURCE URL: {source.source_url or "Not provided"}
SOURCE TITLE: {source.title or "Untitled"}

SOURCE CONTENT:
{source.content}
"""
        source_sections.append(section)

    source_material = "\n\n".join(source_sections)

    # 5. Run product-aware structured research extraction.
    pipeline_result = research_company(
        source_material=source_material,
        config=config,
    )

    extraction = pipeline_result["extraction"]

    # 6. Create a reproducible configuration snapshot.
    config_json = json.dumps(
        config,
        ensure_ascii=False,
        sort_keys=True,
    )

    config_hash = hashlib.sha256(
        config_json.encode("utf-8")
    ).hexdigest()

    run_data = ResearchRunCreate(
        company_id=company_id,
        product_id=config["product_id"],
        config_snapshot=config,
        config_hash=config_hash,
        model_name=MODEL,
        prompt_version=PROMPT_VERSION,
    )

    # 7. Persist extraction regardless of quote-validation outcome.
    persistence_result = persist_research_extraction(
        connection=connection,
        run_data=run_data,
        sources=evidence_sources,
        extraction=extraction,
        usage=pipeline_result["usage"],
    )

    # 8. Validate all persisted extraction candidates.
    run_id = persistence_result["run_id"]

    validation_result = validate_candidates_for_run(
        connection=connection,
        run_id=run_id,
    )

    # 9. Promote candidates that pass all mandatory validations.
    promotion_result = promote_eligible_candidates_for_run(
        connection=connection,
        run_id=run_id,
    )

    # 10. Qualification is deferred until findings are reviewed
    # and explicitly accepted.
    qualification_result = None
    aggregation = None

    # 11. Return the combined result.
    return {
        "company": company,
        "research_run": persistence_result,
        "extraction": extraction,
        "evidence_errors": pipeline_result["evidence_errors"],
        "is_valid": pipeline_result["is_valid"],
        "aggregation": aggregation,
        "validation": validation_result,
        "promotion": promotion_result,
        "qualification": qualification_result,
        "usage": pipeline_result["usage"],
    }


def validate_existing_research_run(
    connection: sqlite3.Connection,
    run_id: int,
) -> dict:
    """
    Resume processing of an existing research run.

    This operation:
    1. Validates previously persisted extraction candidates.
    2. Promotes candidates eligible for promotion.

    It does not perform new research extraction.
    """

    # 1. Validate existing candidates.
    validation_result = validate_candidates_for_run(
        connection=connection,
        run_id=run_id,
    )

    # 2. Promote candidates that pass all mandatory validations.
    promotion_result = promote_eligible_candidates_for_run(
        connection=connection,
        run_id=run_id,
    )

    return {
        "run_id": run_id,
        "validation": validation_result,
        "promotion": promotion_result,
    }
