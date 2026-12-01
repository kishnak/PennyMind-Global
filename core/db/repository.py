import sqlite3
import json
import hashlib
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
import pandas as pd
from core.engine import Stock, Evidence

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = ROOT / "data" / "pennymind.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

class DatabaseRepository:
    def __init__(self, db_path: Path = DEFAULT_DB_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def init_db(self):
        """Run schema script to ensure tables and indexes exist."""
        with self._get_conn() as conn:
            with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
                conn.executescript(f.read())
            conn.commit()

    # --- Company Operations ---
    def upsert_company(self, stock: Stock) -> int:
        query = """
        INSERT INTO companies (
            symbol, company_name, market, exchange, currency, price,
            market_cap, avg_daily_value, free_float_pct, sector,
            isin_or_cik, website, source_url, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(market, symbol) DO UPDATE SET
            company_name=excluded.company_name,
            exchange=excluded.exchange,
            currency=excluded.currency,
            price=excluded.price,
            market_cap=excluded.market_cap,
            avg_daily_value=excluded.avg_daily_value,
            free_float_pct=excluded.free_float_pct,
            sector=excluded.sector,
            isin_or_cik=excluded.isin_or_cik,
            website=excluded.website,
            source_url=excluded.source_url,
            updated_at=CURRENT_TIMESTAMP
        RETURNING id;
        """
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (
                stock.symbol.upper(), stock.company_name, stock.market, stock.exchange, stock.currency,
                stock.price, stock.market_cap, stock.avg_daily_value, stock.free_float_pct,
                stock.sector, stock.isin_or_cik, stock.website, stock.source_url
            ))
            row = cursor.fetchone()
            conn.commit()
            return row["id"] if row else -1

    def get_company(self, market: str, symbol: str) -> Optional[Dict[str, Any]]:
        query = "SELECT * FROM companies WHERE LOWER(market) = LOWER(?) AND LOWER(symbol) = LOWER(?);"
        with self._get_conn() as conn:
            row = conn.execute(query, (market, symbol)).fetchone()
            return dict(row) if row else None

    def list_companies(self, market: Optional[str] = None) -> List[Dict[str, Any]]:
        query = "SELECT * FROM companies"
        params = []
        if market and market != "All Markets":
            query += " WHERE LOWER(market) = LOWER(?)"
            params.append(market)
        query += " ORDER BY market, symbol;"
        with self._get_conn() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    # --- Document Ingestion & Storage ---
    def add_document(
        self,
        company_id: int,
        document_type: str,
        source_name: str,
        source_url: str,
        title: str,
        reporting_period: Optional[str] = None,
        published_date: Optional[datetime] = None,
        raw_content: Optional[str] = None
    ) -> int:
        checksum = None
        if raw_content:
            checksum = hashlib.sha256(raw_content.encode("utf-8")).hexdigest()

        query = """
        INSERT INTO documents (
            company_id, document_type, source_name, source_url, title,
            reporting_period, published_date, checksum_sha256, raw_content, extraction_status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'extracted')
        RETURNING id;
        """
        pub_date_str = published_date.isoformat() if published_date else datetime.now(timezone.utc).isoformat()
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (
                company_id, document_type, source_name, source_url, title,
                reporting_period, pub_date_str, checksum, raw_content
            ))
            row = cursor.fetchone()
            conn.commit()
            return row["id"] if row else -1

    def list_documents(self, company_id: int) -> List[Dict[str, Any]]:
        query = "SELECT * FROM documents WHERE company_id = ? ORDER BY published_date DESC;"
        with self._get_conn() as conn:
            return [dict(r) for r in conn.execute(query, (company_id,)).fetchall()]

    # --- Evidence Operations ---
    def add_evidence(self, market: str, evidence: Evidence, document_id: Optional[int] = None) -> int:
        company = self.get_company(market, evidence.stock_symbol)
        if not company:
            raise ValueError(f"Company {market}:{evidence.stock_symbol} does not exist in registry.")

        query = """
        INSERT INTO evidence_items (
            company_id, document_id, category, title, summary,
            source_name, source_url, polarity, verification, materiality, observed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        RETURNING id;
        """
        obs_date_str = evidence.observed_at.isoformat() if evidence.observed_at else datetime.now(timezone.utc).isoformat()
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (
                company["id"], document_id, evidence.category, evidence.title, evidence.summary,
                evidence.source_name, evidence.source_url, evidence.polarity, evidence.verification,
                evidence.materiality, obs_date_str
            ))
            row = cursor.fetchone()
            conn.commit()
            return row["id"] if row else -1

    def get_evidence_for_company(self, company_id: int) -> List[Evidence]:
        query = """
        SELECT e.*, c.symbol as stock_symbol
        FROM evidence_items e
        JOIN companies c ON e.company_id = c.id
        WHERE e.company_id = ?
        ORDER BY e.observed_at DESC, e.materiality DESC;
        """
        with self._get_conn() as conn:
            rows = conn.execute(query, (company_id,)).fetchall()
            out = []
            for r in rows:
                out.append(Evidence(
                    stock_symbol=r["stock_symbol"],
                    category=r["category"],
                    title=r["title"],
                    summary=r["summary"],
                    source_name=r["source_name"],
                    source_url=r["source_url"],
                    polarity=r["polarity"],
                    verification=r["verification"],
                    materiality=r["materiality"],
                    observed_at=datetime.fromisoformat(r["observed_at"]) if isinstance(r["observed_at"], str) else r["observed_at"]
                ))
            return out

    # --- Research Runs & Assessment History ---
    def record_research_run(self, company_id: int, assessment: Dict[str, Any]) -> int:
        query = """
        INSERT INTO research_runs (
            company_id, classification, overall_score, growth_score,
            financial_quality_score, governance_risk_score, market_quality_score,
            evidence_confidence, rationale_json, risk_flags_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        RETURNING id;
        """
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (
                company_id,
                assessment["classification"],
                assessment["overall_score"],
                assessment["growth_score"],
                assessment["financial_quality_score"],
                assessment["governance_risk_score"],
                assessment["market_quality_score"],
                assessment["evidence_confidence"],
                json.dumps(assessment.get("rationale", [])),
                json.dumps(assessment.get("risk_flags", []))
            ))
            row = cursor.fetchone()
            conn.commit()
            return row["id"] if row else -1

    # --- Review Queue Management ---
    def enqueue_review(
        self,
        market: str,
        symbol: str,
        trigger_reason: str,
        priority: str = "medium",
        notes: Optional[str] = None
    ) -> int:
        company = self.get_company(market, symbol)
        if not company:
            raise ValueError(f"Company {market}:{symbol} does not exist.")

        # Avoid duplicate pending items with the same trigger reason
        check_query = """
        SELECT id FROM review_queue
        WHERE company_id = ? AND trigger_reason = ? AND status = 'pending';
        """
        with self._get_conn() as conn:
            existing = conn.execute(check_query, (company["id"], trigger_reason)).fetchone()
            if existing:
                return existing["id"]

            insert_query = """
            INSERT INTO review_queue (company_id, priority, trigger_reason, status, notes)
            VALUES (?, ?, ?, 'pending', ?)
            RETURNING id;
            """
            cursor = conn.cursor()
            cursor.execute(insert_query, (company["id"], priority, trigger_reason, notes))
            row = cursor.fetchone()
            conn.commit()
            return row["id"] if row else -1

    def list_review_queue(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        query = """
        SELECT r.*, c.symbol, c.company_name, c.market, c.exchange, c.currency, c.price
        FROM review_queue r
        JOIN companies c ON r.company_id = c.id
        """
        params = []
        if status:
            query += " WHERE r.status = ?"
            params.append(status)
        query += " ORDER BY CASE r.priority WHEN 'critical' THEN 1 WHEN 'high' THEN 2 WHEN 'medium' THEN 3 ELSE 4 END, r.created_at DESC;"

        with self._get_conn() as conn:
            return [dict(row) for row in conn.execute(query, params).fetchall()]

    def update_review_status(self, review_id: int, status: str, notes: Optional[str] = None) -> bool:
        query = """
        UPDATE review_queue
        SET status = ?, notes = COALESCE(?, notes), updated_at = CURRENT_TIMESTAMP
        WHERE id = ?;
        """
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (status, notes, review_id))
            conn.commit()
            return cursor.rowcount > 0

    # --- Seed / Reseed Helpers ---
    def seed_default_data_if_empty(self):
        with self._get_conn() as conn:
            count = conn.execute("SELECT COUNT(*) as cnt FROM companies;").fetchone()["cnt"]
            if count > 0:
                return

        # Seed companies from universe_template.csv
        csv_path = ROOT / "data" / "universe_template.csv"
        if csv_path.exists():
            df = pd.read_csv(csv_path).fillna("")
            for row in df.to_dict("records"):
                clean_row = {
                    k: (float(v) if k in ("price", "market_cap", "avg_daily_value", "free_float_pct") and v != "" else v if v != "" else None)
                    for k, v in row.items() if k in Stock.model_fields
                }
                stock = Stock(**clean_row)
                self.upsert_company(stock)

        # Seed rich multi-tier evidence
        seed_evidence = [
            ("India", Evidence(
                stock_symbol="SUZLON", category="financial",
                title="Q2 Net Profit Surges 200% YoY",
                summary="Revenue up 48% YoY, EBITDA margins expanded to 14.2% on record deliveries.",
                source_name="NSE Corporate Disclosure", source_url="https://www.nseindia.com",
                polarity="positive", verification="official", materiality=5
            )),
            ("India", Evidence(
                stock_symbol="SUZLON", category="catalyst",
                title="1166 MW Commercial Order from NTPC",
                summary="Largest single renewable wind turbine order in corporate history.",
                source_name="Company Press Release", source_url="https://www.nseindia.com",
                polarity="positive", verification="official", materiality=5
            )),
            ("India", Evidence(
                stock_symbol="SUZLON", category="financial",
                title="Balance Sheet De-leveraged to Net Cash",
                summary="Completed debt reduction from peak ₹12,000 Cr to zero net debt.",
                source_name="BSE Audited Financials", source_url="https://www.bseindia.com",
                polarity="positive", verification="official", materiality=4
            )),
            ("USA", Evidence(
                stock_symbol="SOUN", category="catalyst",
                title="Global Automotive In-Vehicle AI Deployment",
                summary="Expanded SoundHound Chat AI rollout across multiple European automotive brands.",
                source_name="SEC 8-K Disclosure", source_url="https://www.sec.gov",
                polarity="positive", verification="official", materiality=4
            )),
            ("USA", Evidence(
                stock_symbol="SOUN", category="financial",
                title="Q3 Revenue Increased 89% YoY",
                summary="Topline accelerated to $25.1M driven by enterprise voice subscriptions.",
                source_name="SEC 10-Q Filing", source_url="https://www.sec.gov",
                polarity="positive", verification="official", materiality=4
            )),
            ("USA", Evidence(
                stock_symbol="SOUN", category="financial",
                title="Negative Operating Cash Flow & Net Losses",
                summary="Company continues to report quarterly operating losses as R&D spending remains high.",
                source_name="SEC 10-Q Filing", source_url="https://www.sec.gov",
                polarity="negative", verification="official", materiality=3
            )),
            ("India", Evidence(
                stock_symbol="IDEA", category="financial",
                title="Stagnant ARPU Growth & Legacy Debt",
                summary="High AGR dues and outstanding bank obligations constrain capital expenditure.",
                source_name="NSE Disclosures", source_url="https://www.nseindia.com",
                polarity="negative", verification="official", materiality=4
            )),
            ("India", Evidence(
                stock_symbol="IDEA", category="market",
                title="Ongoing Equity Dilution Pressure",
                summary="Significant equity conversions and vendor debt settlements dilute existing equity float.",
                source_name="BSE Regulatory Filings", source_url="https://www.bseindia.com",
                polarity="negative", verification="official", materiality=3
            )),
            ("Singapore", Evidence(
                stock_symbol="541", category="legal",
                title="Insolvency Proceedings & Judicial Management",
                summary="Company filed for Chapter 11 restructuring; judicial management ongoing in Singapore.",
                source_name="SGX Regulatory Announcement", source_url="https://www.sgx.com",
                polarity="negative", verification="official", materiality=5
            )),
            ("Singapore", Evidence(
                stock_symbol="541", category="governance",
                title="Auditor Disclaimer of Opinion & Trading Suspension",
                summary="Auditors issued disclaimer due to going-concern uncertainties; shares suspended.",
                source_name="SGX Company Disclosures", source_url="https://www.sgx.com",
                polarity="negative", verification="official", materiality=5
            )),
            ("Singapore", Evidence(
                stock_symbol="541", category="financial",
                title="Severe Negative Equity & Debt Default",
                summary="Total liabilities exceed total assets with severe liquidity distress.",
                source_name="SGX Annual Report", source_url="https://www.sgx.com",
                polarity="negative", verification="official", materiality=5
            )),
            ("Singapore", Evidence(
                stock_symbol="AWG", category="filing",
                title="Notice of Annual General Meeting",
                summary="Routine AGM announcement; minimal new business growth information provided.",
                source_name="SGX Announcement", source_url="https://www.sgx.com",
                polarity="neutral", verification="official", materiality=1
            ))
        ]

        for market, ev in seed_evidence:
            try:
                self.add_evidence(market, ev)
            except Exception:
                pass

        # Seed 2 sample items in review queue to populate the Research Intelligence Feed
        try:
            self.enqueue_review("India", "SUZLON", "Accelerating YoY Revenue & Debt Clearance", "high", "Requires verification of Q3 order backlog")
            self.enqueue_review("Singapore", "541", "Severe Auditor Disclaimer & Insolvency Risk", "critical", "Trading suspension in place; assess liquidation exposure")
        except Exception:
            pass


_repo_instance = None

def get_repo(db_path: Optional[Path] = None) -> DatabaseRepository:
    global _repo_instance
    if _repo_instance is None or db_path is not None:
        _repo_instance = DatabaseRepository(db_path or DEFAULT_DB_PATH)
    return _repo_instance
