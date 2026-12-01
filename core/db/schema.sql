-- PennyMind Global Relational Persistence Schema
-- SQLite3 with WAL mode and foreign key constraints

CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    company_name TEXT NOT NULL,
    market TEXT NOT NULL CHECK(market IN ('India', 'USA', 'Singapore')),
    exchange TEXT NOT NULL,
    currency TEXT NOT NULL,
    price REAL NOT NULL,
    market_cap REAL,
    avg_daily_value REAL,
    free_float_pct REAL,
    sector TEXT,
    isin_or_cik TEXT,
    website TEXT,
    source_url TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(market, symbol)
);

CREATE INDEX IF NOT EXISTS idx_companies_market ON companies(market);
CREATE INDEX IF NOT EXISTS idx_companies_symbol ON companies(symbol);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    document_type TEXT NOT NULL, -- e.g. '10-K', '10-Q', '8-K', 'Annual Report', 'Quarterly Results', 'Announcement'
    source_name TEXT NOT NULL,  -- e.g. 'SEC EDGAR', 'NSE Corporate Filing', 'SGX Announcement'
    source_url TEXT NOT NULL,
    title TEXT NOT NULL,
    reporting_period TEXT,      -- e.g. '2024-Q3', 'FY2024'
    published_date TIMESTAMP,
    checksum_sha256 TEXT,
    raw_content TEXT,
    extraction_status TEXT DEFAULT 'pending' CHECK(extraction_status IN ('pending', 'extracted', 'failed', 'verified')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_documents_company ON documents(company_id);
CREATE INDEX IF NOT EXISTS idx_documents_checksum ON documents(checksum_sha256);

CREATE TABLE IF NOT EXISTS evidence_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,
    category TEXT NOT NULL CHECK(category IN ('financial', 'filing', 'news', 'legal', 'market', 'governance', 'catalyst')),
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_url TEXT NOT NULL,
    polarity TEXT NOT NULL DEFAULT 'neutral' CHECK(polarity IN ('positive', 'negative', 'neutral', 'contradictory')),
    verification TEXT NOT NULL DEFAULT 'unverified' CHECK(verification IN ('official', 'reputable_secondary', 'unverified')),
    materiality INTEGER NOT NULL DEFAULT 1 CHECK(materiality BETWEEN 1 AND 5),
    observed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_evidence_company ON evidence_items(company_id);
CREATE INDEX IF NOT EXISTS idx_evidence_category ON evidence_items(category);

CREATE TABLE IF NOT EXISTS research_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    classification TEXT NOT NULL,
    overall_score REAL NOT NULL,
    growth_score REAL NOT NULL,
    financial_quality_score REAL NOT NULL,
    governance_risk_score REAL NOT NULL,
    market_quality_score REAL NOT NULL,
    evidence_confidence REAL NOT NULL,
    rationale_json TEXT, -- JSON array of strings
    risk_flags_json TEXT, -- JSON array of strings
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_research_company ON research_runs(company_id);
CREATE INDEX IF NOT EXISTS idx_research_created ON research_runs(created_at DESC);

CREATE TABLE IF NOT EXISTS review_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    priority TEXT NOT NULL DEFAULT 'medium' CHECK(priority IN ('critical', 'high', 'medium', 'low')),
    trigger_reason TEXT NOT NULL, -- e.g. 'Volume Anomaly', 'New SEC 8-K', 'Severe Governance Risk'
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'reviewing', 'accepted', 'rejected', 'needs_more_evidence')),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_review_status ON review_queue(status);
CREATE INDEX IF NOT EXISTS idx_review_priority ON review_queue(priority);
