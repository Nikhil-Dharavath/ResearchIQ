
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


EntityType = Literal[
    "company",
    "government_contract",
    "product",
    "capability",
    "organisation",
]

SourceCategory = Literal[
    "official_government",
    "company_primary",
    "industry_association",
    "reputable_secondary",
]


class DefenceIntelligenceConfig(BaseModel):
    """Shared configuration for the Indian defence intelligence domain."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    config_id: str = "defence_intelligence"
    version: str = "1.0.0"

    domain: str = "Indian defence industrial ecosystem"
    jurisdiction: str = "India"

    scope: str = (
        "Research Indian defence manufacturers, MSMEs, startups, "
        "suppliers, products, capabilities, procurement activity "
        "and defence export activity."
    )

    entity_types: tuple[EntityType, ...] = (
        "company",
        "government_contract",
        "product",
        "capability",
        "organisation",
    )

    source_hierarchy: tuple[SourceCategory, ...] = (
        "official_government",
        "company_primary",
        "industry_association",
        "reputable_secondary",
    )

    evidence_rules: tuple[str, ...] = (
        "Every factual finding must have traceable source provenance.",
        "Preserve source URLs and document titles wherever available.",
        "Distinguish verified facts from interpretations and inferences.",
        "Do not invent missing information or imply unsupported certainty.",
        "Record publication dates separately from retrieval dates.",
        "Preserve contradictory evidence rather than silently resolving it.",
    )


DEFENCE_INTELLIGENCE_CONFIG = DefenceIntelligenceConfig()
