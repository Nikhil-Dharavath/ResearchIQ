
import re


def normalize_text(text: str) -> str:
    """
    Normalize whitespace without changing the actual words.

    This allows line breaks and repeated spaces to differ
    without treating a paraphrase as an exact quotation.
    """
    return re.sub(r"\s+", " ", text).strip()


def _validation_result(
    validation_type: str,
    status: str,
    message: str,
    details: dict | None = None,
) -> dict:
    return {
        "validation_type": validation_type,
        "status": status,
        "message": message,
        "details": details or {},
    }


def validate_source_attribution(
    candidate,
    sources_by_key: dict,
) -> dict:
    """
    Check whether a candidate references a source
    supplied to its research run.
    """

    source_key = getattr(candidate, "source_key", None)

    if not source_key:
        return _validation_result(
            validation_type="source_attribution",
            status="failed",
            message="Candidate does not identify a source.",
        )

    if source_key not in sources_by_key:
        return _validation_result(
            validation_type="source_attribution",
            status="failed",
            message="Candidate references an unknown source key.",
            details={"source_key": source_key},
        )

    return _validation_result(
        validation_type="source_attribution",
        status="passed",
        message="Candidate references a source belonging to this run.",
        details={"source_key": source_key},
    )



def validate_quote_authenticity(
    candidate,
    source_content: str | None,
) -> dict:
    """
    Check whether the candidate's quotation occurs
    in its attributed source.

    Only whitespace is normalized. Words and punctuation
    are otherwise preserved.
    """

    if not isinstance(source_content, str):
        return _validation_result(
            validation_type="quote_authenticity",
            status="skipped",
            message="Quote validation skipped because source content is unavailable or invalid.",
        )

    quote = getattr(candidate, "evidence_quote", "")

    if not isinstance(quote, str) or not quote.strip():
        return _validation_result(
            validation_type="quote_authenticity",
            status="failed",
            message="Candidate contains an empty or invalid evidence quotation.",
        )

    normalized_quote = normalize_text(quote)
    normalized_source = normalize_text(source_content)

    if normalized_quote not in normalized_source:
        return _validation_result(
            validation_type="quote_authenticity",
            status="failed",
            message="Evidence quotation was not found in its attributed source.",
            details={
                "source_length": len(normalized_source),
                "quote_length": len(normalized_quote),
            },
        )

    return _validation_result(
        validation_type="quote_authenticity",
        status="passed",
        message="Evidence quotation was found in its attributed source.",
        details={"quote_length": len(normalized_quote)},
    )


def validate_candidate_provenance(
    candidate,
    sources_by_key: dict,
) -> list[dict]:
    """
    Run source attribution and quote authenticity
    independently for one candidate.
    """

    attribution = validate_source_attribution(
        candidate,
        sources_by_key,
    )

    if attribution["status"] != "passed":
        quote_validation = validate_quote_authenticity(
            candidate,
            source_content=None,
        )
    else:
        source_key = candidate.source_key
        source_content = sources_by_key[source_key]

        quote_validation = validate_quote_authenticity(
            candidate,
            source_content=source_content,
        )

    return [attribution, quote_validation]
