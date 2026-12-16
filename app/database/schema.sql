
PRAGMA foreign_keys = ON;

-- 1. Companies
CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT NOT NULL UNIQUE,
    website TEXT,
    industry TEXT,
    business_model TEXT,
    city TEXT,
    country TEXT,
    company_size TEXT,

    qualification_status TEXT DEFAULT 'unreviewed'
        CHECK (qualification_status IN (
            'unreviewed',
            'researching',
            'qualified',
            'disqualified',
            'discovery'
        )),

    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);


-- 2. Research findings
CREATE TABLE IF NOT EXISTS research_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    company_id INTEGER NOT NULL,
    record_type TEXT NOT NULL,
    title TEXT NOT NULL,
    finding TEXT NOT NULL,

    source_name TEXT,
    source_url TEXT,
    source_date TEXT,

    verification_status TEXT DEFAULT 'unverified'
        CHECK (verification_status IN (
            'unverified',
            'source_identified',
            'verified',
            'disputed'
        )),

    confidence TEXT DEFAULT 'medium'
        CHECK (confidence IN ('low', 'medium', 'high')),

    researched_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (company_id)
        REFERENCES companies(id)
        ON DELETE CASCADE
);


-- 3. Contacts
CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    company_id INTEGER NOT NULL,
    full_name TEXT NOT NULL,
    job_title TEXT,

    professional_email TEXT,
    phone TEXT,
    linkedin_url TEXT,
    source_url TEXT,

    verification_status TEXT DEFAULT 'unverified'
        CHECK (verification_status IN (
            'unverified',
            'verified',
            'outdated'
        )),

    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (company_id)
        REFERENCES companies(id)
        ON DELETE CASCADE
);


-- 4. Outreach
CREATE TABLE IF NOT EXISTS outreach (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    company_id INTEGER NOT NULL,
    contact_id INTEGER,

    channel TEXT NOT NULL,
    subject TEXT,
    message TEXT,

    status TEXT DEFAULT 'draft'
        CHECK (status IN (
            'draft',
            'pending_approval',
            'approved',
            'sent',
            'replied',
            'bounced',
            'opted_out'
        )),

    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    sent_at TEXT,

    FOREIGN KEY (company_id)
        REFERENCES companies(id)
        ON DELETE CASCADE,

    FOREIGN KEY (contact_id)
        REFERENCES contacts(id)
        ON DELETE SET NULL
);


-- 5. Activities
CREATE TABLE IF NOT EXISTS activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    company_id INTEGER NOT NULL,
    contact_id INTEGER,

    activity_type TEXT NOT NULL,
    description TEXT,

    occurred_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (company_id)
        REFERENCES companies(id)
        ON DELETE CASCADE,

    FOREIGN KEY (contact_id)
        REFERENCES contacts(id)
        ON DELETE SET NULL
);


-- Indexes for frequently queried relationships
CREATE INDEX IF NOT EXISTS idx_research_company
ON research_records(company_id);

CREATE INDEX IF NOT EXISTS idx_contacts_company
ON contacts(company_id);

CREATE INDEX IF NOT EXISTS idx_outreach_company
ON outreach(company_id);

CREATE INDEX IF NOT EXISTS idx_activities_company
ON activities(company_id);



-- 6. Research runs
CREATE TABLE IF NOT EXISTS research_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    company_id INTEGER NOT NULL,
    product_id TEXT NOT NULL,

    -- Historical snapshot of the complete product configuration
    config_snapshot_json TEXT NOT NULL,
    config_hash TEXT NOT NULL,

    model_name TEXT NOT NULL,
    prompt_version TEXT,

    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'completed', 'failed')),

    -- Preserve the complete structured extraction, including rejected findings
    raw_extraction_json TEXT,

    input_tokens INTEGER,
    output_tokens INTEGER,
    total_tokens INTEGER,

    error_message TEXT,

    started_at TEXT DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT,

    FOREIGN KEY (company_id)
        REFERENCES companies(id)
        ON DELETE CASCADE
);


-- 7. Evidence sources
CREATE TABLE IF NOT EXISTS evidence_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    run_id INTEGER NOT NULL,
    source_key TEXT NOT NULL DEFAULT '',

    source_type TEXT NOT NULL
        CHECK (source_type IN ('webpage', 'pdf', 'document', 'other')),

    source_name TEXT,
    source_url TEXT,
    title TEXT,

    -- Retrieved source content used by the research pipeline
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,

    source_date TEXT,
    retrieved_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (run_id)
        REFERENCES research_runs(id)
        ON DELETE CASCADE,

    UNIQUE (id, run_id)
);


CREATE UNIQUE INDEX IF NOT EXISTS idx_evidence_source_key
ON evidence_sources(run_id, source_key);


-- 8. Research findings
CREATE TABLE IF NOT EXISTS research_findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    run_id INTEGER NOT NULL,
    source_id INTEGER NOT NULL,

    title TEXT NOT NULL,
    finding TEXT NOT NULL,
    evidence_quote TEXT NOT NULL,

    confidence TEXT NOT NULL DEFAULT 'medium'
        CHECK (confidence IN ('low', 'medium', 'high')),

    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'accepted', 'rejected')),

    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (run_id)
        REFERENCES research_runs(id)
        ON DELETE CASCADE,

    FOREIGN KEY (source_id, run_id)
        REFERENCES evidence_sources(id, run_id)
        ON DELETE CASCADE
);


-- 9. Finding-to-criterion mappings
CREATE TABLE IF NOT EXISTS finding_criterion_mappings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    finding_id INTEGER NOT NULL,
    criterion TEXT NOT NULL,

    evidence_direction TEXT NOT NULL
        CHECK (evidence_direction IN ('supports', 'contradicts')),

    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (finding_id)
        REFERENCES research_findings(id)
        ON DELETE CASCADE,

    UNIQUE (finding_id, criterion)
);


-- 10. Finding validation results
CREATE TABLE IF NOT EXISTS finding_validation_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    finding_id INTEGER NOT NULL,

    validation_type TEXT NOT NULL,

    status TEXT NOT NULL
        CHECK (status IN ('passed', 'failed', 'warning', 'skipped')),

    result_details_json TEXT,
    message TEXT,

    validated_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (finding_id)
        REFERENCES research_findings(id)
        ON DELETE CASCADE
);


-- Indexes for research queries
CREATE INDEX IF NOT EXISTS idx_research_runs_company
ON research_runs(company_id);

CREATE INDEX IF NOT EXISTS idx_research_runs_product
ON research_runs(product_id);

CREATE INDEX IF NOT EXISTS idx_evidence_sources_run
ON evidence_sources(run_id);

CREATE INDEX IF NOT EXISTS idx_research_findings_run
ON research_findings(run_id);

CREATE INDEX IF NOT EXISTS idx_research_findings_status
ON research_findings(status);

CREATE INDEX IF NOT EXISTS idx_finding_mappings_finding
ON finding_criterion_mappings(finding_id);

CREATE INDEX IF NOT EXISTS idx_validation_results_finding
ON finding_validation_results(finding_id);




-- 11. Extraction candidates
-- Every finding generated by the LLM is preserved here,
-- including findings with missing or invalid source attribution.

CREATE TABLE IF NOT EXISTS extraction_candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    run_id INTEGER NOT NULL,

    -- The source identifier returned by the LLM.
    -- May be absent or unresolved.
    source_key TEXT,

    -- Resolved database source ID, if attribution succeeds.
    source_id INTEGER,

    -- Original individual candidate JSON.
    raw_candidate_json TEXT NOT NULL,

    title TEXT NOT NULL,
    finding TEXT NOT NULL,
    evidence_quote TEXT NOT NULL,

    confidence TEXT NOT NULL DEFAULT 'medium'
        CHECK (confidence IN ('low', 'medium', 'high')),

    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'rejected', 'promoted')),

    -- Links this candidate to its accepted research finding.
    promoted_finding_id INTEGER UNIQUE,

    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (run_id)
        REFERENCES research_runs(id)
        ON DELETE CASCADE,

    FOREIGN KEY (source_id, run_id)
        REFERENCES evidence_sources(id, run_id)
        ON DELETE CASCADE,

    FOREIGN KEY (promoted_finding_id)
        REFERENCES research_findings(id)
        ON DELETE SET NULL
);


-- 12. Original criterion mappings for extraction candidates
CREATE TABLE IF NOT EXISTS candidate_criterion_mappings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    candidate_id INTEGER NOT NULL,
    criterion TEXT NOT NULL,

    evidence_direction TEXT NOT NULL
        CHECK (evidence_direction IN ('supports', 'contradicts')),

    FOREIGN KEY (candidate_id)
        REFERENCES extraction_candidates(id)
        ON DELETE CASCADE,

    UNIQUE (candidate_id, criterion)
);


-- 13. Research dimension mappings
-- Dimensions classify findings by research topic.
-- They are independent of product qualification criteria.

CREATE TABLE IF NOT EXISTS candidate_research_dimension_mappings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    candidate_id INTEGER NOT NULL,
    dimension_id TEXT NOT NULL
        CHECK (length(trim(dimension_id)) > 0),

    FOREIGN KEY (candidate_id)
        REFERENCES extraction_candidates(id)
        ON DELETE CASCADE,

    UNIQUE (candidate_id, dimension_id)
);


CREATE TABLE IF NOT EXISTS finding_research_dimension_mappings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    finding_id INTEGER NOT NULL,
    dimension_id TEXT NOT NULL
        CHECK (length(trim(dimension_id)) > 0),

    FOREIGN KEY (finding_id)
        REFERENCES research_findings(id)
        ON DELETE CASCADE,

    UNIQUE (finding_id, dimension_id)
);


-- Indexes for dimension-based research queries

CREATE INDEX IF NOT EXISTS idx_candidate_research_dimension
ON candidate_research_dimension_mappings(dimension_id);

CREATE INDEX IF NOT EXISTS idx_finding_research_dimension
ON finding_research_dimension_mappings(dimension_id);


-- 14. Validation attempts
-- Each attempt represents one execution of candidate validation
-- for a research run. An attempt may cover all candidates or
-- a selected subset during a retry.

CREATE TABLE IF NOT EXISTS validation_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    run_id INTEGER NOT NULL,
    attempt_number INTEGER NOT NULL,

    status TEXT NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'completed', 'failed')),

    model_name TEXT,
    prompt_version TEXT,

    started_at TEXT DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT,

    error_message TEXT,

    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (run_id)
        REFERENCES research_runs(id)
        ON DELETE CASCADE,

    UNIQUE (run_id, attempt_number)
);


CREATE INDEX IF NOT EXISTS idx_validation_attempts_run
ON validation_attempts(run_id);


-- 14. Validation results for extraction candidates
CREATE TABLE IF NOT EXISTS candidate_validation_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    candidate_id INTEGER NOT NULL,
    attempt_id INTEGER,
    validation_type TEXT NOT NULL,

    status TEXT NOT NULL
        CHECK (status IN ('passed', 'failed', 'inconclusive', 'warning', 'skipped')),

    result_details_json TEXT,
    message TEXT,

    validated_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (candidate_id)
        REFERENCES extraction_candidates(id)
        ON DELETE CASCADE
    FOREIGN KEY (attempt_id)
        REFERENCES validation_attempts(id)
        ON DELETE CASCADE
);


-- Indexes for candidate retrieval and evaluation

CREATE INDEX IF NOT EXISTS idx_candidates_run
ON extraction_candidates(run_id);

CREATE INDEX IF NOT EXISTS idx_candidates_source
ON extraction_candidates(source_id);

CREATE INDEX IF NOT EXISTS idx_candidates_status
ON extraction_candidates(status);

CREATE INDEX IF NOT EXISTS idx_candidate_mappings_candidate
ON candidate_criterion_mappings(candidate_id);

CREATE INDEX IF NOT EXISTS idx_candidate_validation_candidate
ON candidate_validation_results(candidate_id);
