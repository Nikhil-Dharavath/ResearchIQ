# ResearchIQ

**Evidence-backed research on Indian manufacturers, where no AI claim counts until a person accepts it.**

Defence organisations publish items they want made in India. A small manufacturer has to work out which items it could make, what it lacks and what to check next. ResearchIQ is being built to answer that with a source behind every claim.

It already turns source documents into checked, human-reviewed findings and scores a company against defence manufacturing criteria. Matching a company to individual items comes next.

> **Status:** in active development. The backend works and is tested. It runs locally on SQLite and is not deployed. The frontend is a static mock-up with placeholder numbers. The problem has not yet been confirmed through interviews with manufacturers.

## Where it is heading

ResearchIQ is the first project in a wider plan: build dependable AI components once, then reuse them in later products. The evidence checks, human review and rule-based scoring are written to work from a configuration, so a different project can supply its own criteria. Defence manufacturing is the first use.

## How it works

```mermaid
flowchart LR
    S["Source documents"] --> E["Extract findings<br/>(LLM)"]
    E --> V{"Three checks"}
    V -->|Any fails| X["Rejected"]
    V -->|Pass or uncertain| H{"Human review"}
    H -->|Rejected| X
    H -->|Accepted| F["Accepted findings"]
    F --> Q["Score against<br/>defence criteria"]
    Q -.-> M["Match to items"]
    M -.-> B["Cited brief"]
```

Dotted steps are planned.

Each finding goes through three checks:

1. **Source attribution:** does it point to a source in this research run?
2. **Quote authenticity:** does the quoted text appear in that source?
3. **Semantic entailment:** does the quote support the claim? A second LLM call judges this.

## Design decisions

| Decision | Why | Cost |
|---|---|---|
| Candidates and accepted findings are stored separately | Model output can be wrong, so it never becomes fact by default | More tables, and a promotion step |
| A person reviews every finding, including those that pass all checks | Someone may spend money based on the result | Slower, and needs a reviewer |
| Plain checks run before the LLM check | An invented quote is caught without paying for a model call | Paraphrased quotes are rejected |
| Scoring uses fixed rules, not an LLM | The same evidence always gives the same score, and each point can be traced | Rules need maintaining |
| Missing information is `unknown`, never "no" | A website that omits a certificate does not prove there is none | Many companies start as `insufficient_evidence` |
| Criteria live in configuration | A new sector needs a new file, not a new pipeline | The configuration must be validated |
| Each run stores its configuration, model and prompt version | Old results can still be explained after a change | Some duplicated data |

## Defence criteria

Process capability, materials and size range, quality certification, testing, related supply history and production capacity.

They are weighted equally for now. Weights will change when manufacturers and buyers tell us what matters most. See [defence_indigenisation.py](app/configurations/defence_indigenisation.py).

## Run it locally

You need Python, Git, and an OpenAI API key for research. The tests do not need a key.

```powershell
git clone https://github.com/Nikhil-Dharavath/ResearchIQ.git
cd ResearchIQ
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Add your key and model name to `.env`, then start the app:

```powershell
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs to try the API. The database is created on first start.

Run the tests:

```powershell
python -m pytest -q
```

GitHub runs the same tests on Linux, and checks and builds the frontend, on [every push](.github/workflows/tests.yml).

## API

| Step | Endpoint |
|---|---|
| Add a company | `POST /companies/` |
| List, search or get companies | `GET /companies/`, `/companies/search?q=...`, `/companies/{company_id}` |
| Research it from supplied sources | `POST /companies/{company_id}/research` |
| Check a run's findings again | `POST /research-runs/{run_id}/validate-candidates` |
| See what needs review | `GET /research-candidates/pending-review` |
| Accept or reject a finding | `POST /research-candidates/{candidate_id}/review` |
| Read accepted findings | `GET /companies/{company_id}/research-findings` |
| Read findings by research dimension | `GET /research-findings/by-dimension/{dimension_id}` |
| Read one finding | `GET /research-findings/{finding_id}` |
| **Score the company** | `GET /companies/{company_id}/qualification` |
| Health check | `GET /health` |

## Code layout

| Folder | Contents |
|---|---|
| `app/ai/` | Extraction, quote checks and the entailment judge |
| `app/services/` | Research workflow, validation, promotion, review and scoring |
| `app/routes/` | API endpoints |
| `app/configurations/` | Scoring criteria |
| `app/database/` | Schema, connection and migrations |
| `tests/` | Automated tests, with model calls faked |
| `engineering_lab/` | Small learning exercises, separate from the app |

[test_qualification_routes.py](tests/test_qualification_routes.py) follows one company through the API from research to review to score.

## Known limits

- Sources are supplied by the user. ResearchIQ does not search the web yet.
- Quotes are checked against the text supplied. If that text is an AI-written report, a match shows only that the report said it, not that the original source did.
- The API currently uses the defence criteria only. Other configurations work in code.
- Extraction accuracy has not been measured yet.
- There is no login or access control, so do not expose it to the internet.
- If a model call still fails after the OpenAI client's own retries, the research request fails. Findings extracted before the failure stay saved but unchecked.

## Roadmap

1. PostgreSQL and Docker, with tests on every push
2. Import of AI-written research dossiers, checked against their original sources
3. Defence items, and matching a company to each one
4. Measured extraction quality, with before-and-after reports
5. Cited answers over stored evidence
6. A research agent that stops for approval
7. Browser interface, access control and cloud deployment
8. A pilot with a real manufacturer

---

Built by [Nikhil Dharavath](https://github.com/Nikhil-Dharavath).
