# ResearchIQ

**An evidence-driven research intelligence platform built with Python, FastAPI and LLM-powered research workflows.**

ResearchIQ is an evolving AI engineering project focused on transforming source material into structured, traceable and reviewable research intelligence.

The project explores how LLM-based extraction can be combined with deterministic validation, evidence provenance, human review and structured data retrieval to build more reliable AI research systems.

> **Project status:** Active development. The current implementation includes company research orchestration, structured extraction, evidence validation, candidate review, finding promotion and research-intelligence APIs. Broader research-agent and dossier-ingestion capabilities are under development.

---

## Objectives

ResearchIQ aims to develop an architecture for:

- Extracting structured intelligence from source documents.
- Preserving the relationship between findings and their evidence.
- Validating source attribution, evidence quotations and semantic entailment.
- Separating model-generated candidates from accepted findings.
- Supporting human review of uncertain or inconclusive results.
- Organising findings using configurable research dimensions.
- Exposing accepted intelligence through APIs.

The initial application direction is company intelligence, with a focus on India's defence industrial ecosystem through the TenderIQ domain configuration.

## Current capabilities

| Component | Implementation |
|---|---|
| Backend API | FastAPI |
| Data validation | Pydantic |
| Database | SQLite |
| LLM integration | OpenAI API |
| Research extraction | Structured LLM outputs |
| Evidence validation | Source attribution, quotation authenticity and semantic entailment |
| Candidate lifecycle | Extraction, validation, review and promotion |
| Research organisation | Research-dimension mappings |
| Retrieval | Company and dimension-based research APIs |
| Testing | Pytest |

### Research pipeline

The current research workflow follows this sequence:

1. Register or retrieve a company.
2. Supply source material for research.
3. Apply a product-specific research configuration.
4. Generate structured research findings using an LLM.
5. Persist extracted candidates and source records.
6. Validate source attribution and evidence quotations.
7. Evaluate semantic entailment.
8. Route inconclusive candidates for human review.
9. Promote eligible candidates into accepted research findings.
10. Retrieve accepted findings through research-intelligence APIs.

### Evidence and validation

ResearchIQ separates model-generated extraction candidates from accepted research findings.

The validation workflow includes:

- Source attribution validation.
- Evidence quotation authenticity checks.
- Semantic entailment evaluation.
- Persisted validation attempts and results.
- Human review for inconclusive cases.

This separation is intended to prevent every LLM-generated claim from automatically becoming accepted intelligence.

## Architecture

The application is organised into several layers:

- `app/ai/` — LLM client, research extraction, evidence validation, semantic entailment and candidate validation.
- `app/configurations/` — Product-specific research and qualification configuration.
- `app/studio/configurations/` — Domain-level intelligence configuration.
- `app/database/` — Database schema, connection management and migrations.
- `app/schemas/` — Pydantic request and response models.
- `app/services/` — Research orchestration, persistence, validation, promotion, review, qualification and retrieval.
- `app/routes/` — FastAPI endpoints.
- `app/evaluation/` — Evaluation and benchmarking utilities.
- `tests/` — Automated tests.

## API capabilities

The current API includes:

| Capability | Endpoint |
|---|---|
| Create company | `POST /companies/` |
| List companies | `GET /companies/` |
| Search companies | `GET /companies/search?q=...` |
| Retrieve company | `GET /companies/{company_id}` |
| Execute company research | `POST /companies/{company_id}/research` |
| Validate research candidates | `POST /research-runs/{run_id}/validate-candidates` |
| Retrieve pending review queue | `GET /research-candidates/pending-review` |
| Review candidate | `POST /research-candidates/{candidate_id}/review` |
| Retrieve company findings | `GET /companies/{company_id}/research-findings` |
| Retrieve findings by dimension | `GET /research-findings/by-dimension/{dimension_id}` |
| Retrieve individual finding | `GET /research-findings/{finding_id}` |
| Health check | `GET /health` |

Interactive API documentation is available through FastAPI's `/docs` endpoint when the application is running.

## Technology stack

- Python
- FastAPI
- Pydantic
- SQLite
- OpenAI API
- Pytest
- Uvicorn

## Local development

### Prerequisites

- Python
- Git
- An OpenAI API key
- A configured model name

### Clone the repository

```bash
git clone https://github.com/Nikhil-Dharavath/ResearchIQ.git
cd ResearchIQ
```

### Create a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### Configure environment variables

Create a `.env` file in the project root:

```env
OPENAI_API_KEY=your_api_key
OPENAI_MODEL=your_model_name
```

Do not commit `.env` or expose API credentials.

### Install dependencies

```bash
pip install -r requirements.txt
```

### Run the application

```bash
uvicorn app.main:app --reload
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

Health check:

```text
http://127.0.0.1:8000/health
```

### Run tests

```bash
python -m pytest -q
```

## Engineering principles

ResearchIQ is being developed around the following principles:

1. **Evidence before acceptance:** Model-generated claims should not automatically become accepted findings.
2. **Traceability:** Findings should retain their relationship with source material.
3. **Separation of concerns:** LLM extraction, deterministic validation, persistence and retrieval should have distinct responsibilities.
4. **Human oversight:** Inconclusive results should be reviewable rather than silently accepted.
5. **Configuration-driven research:** Research criteria and domain requirements should be configurable.
6. **Testability:** Important system behaviours should be covered by automated tests.

## Roadmap

Planned engineering milestones include:

- Canonical research output contract.
- Structured research-package ingestion.
- Multi-source evidence relationships.
- Expanded entity and relationship modelling.
- Research Intelligence Framework integration.
- Reusable agent runtime and orchestration.
- Research quality evaluation and observability.
- Deployment and production hardening.

These are development objectives, not claims of completed functionality.

## Project direction

ResearchIQ is being developed as a foundation for a broader AI engineering platform, with specialised research applications such as TenderIQ.

The long-term objective is to explore reusable infrastructure for evidence-driven research, specialised AI agents and structured intelligence workflows.

---

**Author:** Nikhil Dharavath  
**Repository:** https://github.com/Nikhil-Dharavath/ResearchIQ  
**Status:** Active development