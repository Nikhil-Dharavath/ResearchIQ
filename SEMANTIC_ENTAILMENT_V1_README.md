# Semantic Entailment v1 — implementation patch

This patch adds the first isolated semantic-evaluation component. It does **not**
yet wire the evaluator into candidate-validation orchestration or promotion.

## Included files

- `app/ai/semantic_entailment.py` — context selection, evaluator prompt, structured
  Responses API call, verdict-to-validation-status mapping, and usage metadata.
- `app/schemas/research.py` — adds `SemanticEntailmentResult` and the
  `inconclusive` validation status.
- `app/database/schema.sql` — allows `inconclusive` for new database creation.
- `app/database/migrations/001_add_inconclusive_candidate_validation_status.sql`
  — one-time SQLite migration for an existing database.
- `tests/test_semantic_entailment.py` — offline tests using a fake OpenAI client.

## Apply to your local repository

From your `AI Sales Agent` project root, copy the included paths into the
matching locations, replacing `app/schemas/research.py` and
`app/database/schema.sql` with the included versions.

**Do not run the migration yet.** The evaluator is not wired into the service
in this first patch, so the existing database does not need to change yet.
When we integrate persistence in the next step, back up
`data/sales_agent.db` and run the migration exactly once while the application
is stopped. It rebuilds only `candidate_validation_results`, preserves its
existing rows and index, and adds `inconclusive` to the status constraint.

The migration is not automatically invoked by application startup.

## How to call the evaluator

The evaluator uses dependency injection. The caller passes the OpenAI client
and evaluator model; this avoids importing the application's global client
during unit tests and keeps evaluator configuration separate from extraction.

Call it only after source attribution and quote-authenticity checks have passed.

```python
from app.ai.client import client
from app.ai.semantic_entailment import evaluate_semantic_entailment

result = evaluate_semantic_entailment(
    candidate_id=candidate_id,
    finding=finding,
    evidence_quote=evidence_quote,
    source_content=source_content,
    source_title=source_title,
    source_url=source_url,
    client=client,
    model=semantic_evaluator_model,
)
```

`semantic_evaluator_model` should be a separately configurable setting. Do not
silently fall back to the extraction model; choose and configure it explicitly.

## Verdict mapping

- `supported` -> `passed`
- `contradicted` -> `failed`
- `insufficient` -> `inconclusive`
- `ambiguous` -> `inconclusive`

API failures and missing structured outputs raise operational exceptions. They
are not converted into a semantic verdict.

## Verification performed

- `python -m pytest -q tests/test_semantic_entailment.py` — 12 passed.
- `python -m pytest -q --ignore=tests/test_company_routes.py` — 60 passed.
- The complete suite could not be collected in the review environment because
  the `openai` package was not installed there. No real API call was made.

## Not included yet

- Integration into `candidate_validation_service.py`.
- Persisting semantic results through the service.
- Candidate promotion and qualification gating.
- The 50-example human-labelled benchmark and evaluation runner.

Those are the next implementation steps; this patch intentionally keeps the
first slice isolated and testable.
