
import re

from app.schemas.research import CompanyResearchExtraction


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def validate_evidence_quotes(
    extraction: CompanyResearchExtraction,
    source_material: str,
) -> list[str]:

    normalized_source = normalize_text(source_material)
    errors = []

    for index, finding in enumerate(extraction.findings):
        normalized_quote = normalize_text(
            finding.evidence_quote
        )

        if normalized_quote not in normalized_source:
            errors.append(
                f"Finding {index + 1}: Evidence quote "
                "not found in source material."
            )

    return errors
