
from app.ai.client import client, MODEL
from app.ai.evidence_validation import validate_evidence_quotes
from app.ai.evidence_aggregation import aggregate_evidence
from app.schemas.research import CompanyResearchExtraction


GENERAL_RESEARCH_INSTRUCTIONS = """
You are an evidence-based company research analyst.

Your task is to extract factual, company-relevant findings
from the supplied source material.

This is general-purpose research extraction.
You are NOT researching for a particular product,
qualification framework, or scoring system.

Rules:

1. Use only the supplied source material.
2. Do not invent facts or introduce external knowledge.
3. Extract specific, atomic, factual findings.
4. Every finding must have an exact supporting quotation.
5. Preserve the original meaning and context of the evidence.
6. Do not turn assumptions or implications into established facts.
7. Distinguish explicit facts from uncertain interpretations.
8. Assign confidence conservatively.
9. Include relevant contextual findings even when they
   do not relate to any qualification criterion.
10. Leave criterion_mappings empty for general research findings.
11. Use source_key only when a matching source key is
    identifiable in the supplied material.
12. Do not manufacture source keys.

Prioritise factual accuracy, traceability, and useful
company intelligence over the quantity of findings.
"""


def _extract_structured_research(
    source_material: str,
    instructions: str,
):
    """
    Execute structured LLM extraction.

    This helper is shared by general-purpose extraction
    and product-specific research.
    """

    response = client.responses.parse(
        model=MODEL,
        instructions=instructions,
        input=source_material,
        text_format=CompanyResearchExtraction,
    )

    extraction = response.output_parsed

    if extraction is None:
        raise ValueError(
            "The model did not return a structured research extraction."
        )

    usage = {
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
        "total_tokens": response.usage.total_tokens,
    }

    return extraction, usage


def _validate_extraction(
    extraction: CompanyResearchExtraction,
    source_material: str,
) -> list:
    """
    Validate extracted quotations against the supplied source material.
    """

    return validate_evidence_quotes(
        extraction,
        source_material,
    )


def extract_company_research(
    source_material: str,
) -> dict:
    """
    Perform general-purpose company research extraction.

    This function has no dependency on a product configuration
    or qualification criteria.

    Responsibilities:
    1. Extract structured company findings.
    2. Validate supporting quotations.
    3. Return extraction results and token usage.

    It does not perform qualification or evidence aggregation.
    """

    extraction, usage = _extract_structured_research(
        source_material=source_material,
        instructions=GENERAL_RESEARCH_INSTRUCTIONS,
    )

    evidence_errors = _validate_extraction(
        extraction=extraction,
        source_material=source_material,
    )

    return {
        "extraction": extraction,
        "evidence_errors": evidence_errors,
        "is_valid": len(evidence_errors) == 0,
        "aggregation": None,
        "usage": usage,
    }


def _build_product_research_instructions(
    config: dict,
) -> str:
    """
    Build product-specific research instructions from configuration.

    Product-specific qualification knowledge is introduced here,
    rather than inside the general extraction process.
    """

    criteria_text = "\n".join(
        f"- {criterion}: {details['description']}"
        for criterion, details in config["criteria"].items()
    )

    return f"""
You are an evidence-based company research analyst.

You are researching a company for the product:
{config['product_id']}

The valid qualification criteria are:

{criteria_text}

Extract findings using only the supplied source material.

Rules:

1. Do not invent facts.
2. Every finding must have an exact supporting quotation.
3. Map findings only to the criteria listed above.
4. Map findings to all genuinely relevant criteria.
5. Use contradicts only when actual contradictory evidence exists.
6. Do not interpret missing information as negative evidence.
7. Use empty criterion_mappings for contextual findings.
8. Assign confidence conservatively.
"""


def research_company(
    source_material: str,
    config: dict,
) -> dict:
    """
    Perform product-specific company research.

    This function preserves the existing TenderIQ workflow.

    Responsibilities:
    1. Extract structured findings using product criteria.
    2. Validate supporting quotations.
    3. Aggregate evidence against configured criteria
       when quotation validation succeeds.

    Existing orchestration can continue using this function.
    """

    instructions = _build_product_research_instructions(config)

    extraction, usage = _extract_structured_research(
        source_material=source_material,
        instructions=instructions,
    )

    evidence_errors = _validate_extraction(
        extraction=extraction,
        source_material=source_material,
    )

    aggregation = None

    if not evidence_errors:
        aggregation = aggregate_evidence(
            extraction,
            config,
        )

    return {
        "extraction": extraction,
        "evidence_errors": evidence_errors,
        "is_valid": len(evidence_errors) == 0,
        "aggregation": aggregation,
        "usage": usage,
    }
