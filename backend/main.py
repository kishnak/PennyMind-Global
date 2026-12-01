from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from fastapi import FastAPI, HTTPException, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from core.engine import Stock, Evidence, eligible, assess
from core.db.repository import get_repo, DatabaseRepository
from scanners.runner import ScannerOrchestrator

ROOT = Path(__file__).resolve().parents[1]
repo: DatabaseRepository = get_repo()

@asynccontextmanager
async def lifespan(app: FastAPI):
    repo.seed_default_data_if_empty()
    yield

# Pre-seed on module load as well
repo.seed_default_data_if_empty()

app = FastAPI(
    title="PennyMind Global API",
    version="0.3.0",
    description="Autonomous Microcap & Penny Stock Research Intelligence API with Persistent Database & Scanners",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ReviewStatusUpdate(BaseModel):
    status: str = Field(pattern="^(pending|reviewing|accepted|rejected|needs_more_evidence)$")
    notes: Optional[str] = None

class DocumentIngestRequest(BaseModel):
    document_type: str
    source_name: str
    source_url: str
    title: str
    reporting_period: Optional[str] = None
    raw_content: Optional[str] = None

@app.get("/health")
def health():
    companies = repo.list_companies()
    pending_reviews = repo.list_review_queue(status="pending")
    total_evidence = sum(len(repo.get_evidence_for_company(c["id"])) for c in companies)
    return {
        "status": "ok",
        "service": "pennymind-global",
        "stocks_loaded": len(companies),
        "evidence_count": total_evidence,
        "review_queue_pending": len(pending_reviews),
        "database": "sqlite3_wal"
    }

@app.post("/stocks")
def add_stock(stock: Stock):
    stock_id = repo.upsert_company(stock)
    key = f"{stock.market}:{stock.symbol}"
    return {"saved": True, "key": key, "id": stock_id}

@app.get("/stocks")
def get_stocks(market: Optional[str] = None):
    companies = repo.list_companies(market=market)
    return companies

@app.post("/stocks/{market}/{symbol}/evidence")
def add_evidence(market: str, symbol: str, item: Evidence):
    company = repo.get_company(market, symbol)
    if not company:
        raise HTTPException(404, f"Stock {market}:{symbol} not found")
    
    # Ensure symbol matches
    item.stock_symbol = company["symbol"]
    ev_id = repo.add_evidence(market, item)
    all_ev = repo.get_evidence_for_company(company["id"])
    return {"saved": True, "evidence_id": ev_id, "evidence_count": len(all_ev)}

@app.get("/scan")
def scan(market: Optional[str] = None):
    companies = repo.list_companies(market=market)
    out = []
    for c in companies:
        clean_row = {k: v for k, v in c.items() if k in Stock.model_fields and v is not None}
        s = Stock(**clean_row)
        is_ok, _ = eligible(s)
        if is_ok:
            ev_list = repo.get_evidence_for_company(c["id"])
            assessment = assess(s, ev_list)
            # Record research run to database
            repo.record_research_run(c["id"], assessment)
            out.append(assessment)
    out.sort(key=lambda x: x["overall_score"], reverse=True)
    return out

@app.get("/stocks/{market}/{symbol}/research")
def research(market: str, symbol: str):
    company = repo.get_company(market, symbol)
    if not company:
        raise HTTPException(404, f"Stock {market}:{symbol} not found")
    clean_row = {k: v for k, v in company.items() if k in Stock.model_fields and v is not None}
    s = Stock(**clean_row)
    ev_list = repo.get_evidence_for_company(company["id"])
    return assess(s, ev_list)

@app.post("/seed")
def reseed():
    # Clear and re-populate DB
    with repo._get_conn() as conn:
        conn.execute("DELETE FROM review_queue;")
        conn.execute("DELETE FROM research_runs;")
        conn.execute("DELETE FROM evidence_items;")
        conn.execute("DELETE FROM documents;")
        conn.execute("DELETE FROM companies;")
        conn.commit()
    repo.seed_default_data_if_empty()
    companies = repo.list_companies()
    total_ev = sum(len(repo.get_evidence_for_company(c["id"])) for c in companies)
    return {"reseeded": True, "stocks": len(companies), "evidence": total_ev}

# --- New Scanner & Review Queue Endpoints ---

@app.get("/scanners/run")
def run_scanners(auto_enqueue: bool = True):
    orchestrator = ScannerOrchestrator(repo=repo)
    result = orchestrator.run_all(auto_enqueue_review=auto_enqueue)
    return result

@app.get("/review-queue")
def list_review_queue(status: Optional[str] = None):
    return repo.list_review_queue(status=status)

@app.patch("/review-queue/{review_id}")
def update_review(review_id: int, body: ReviewStatusUpdate):
    success = repo.update_review_status(review_id, status=body.status, notes=body.notes)
    if not success:
        raise HTTPException(404, f"Review task #{review_id} not found")
    return {"updated": True, "review_id": review_id, "status": body.status}

@app.get("/documents/{market}/{symbol}")
def list_documents(market: str, symbol: str):
    company = repo.get_company(market, symbol)
    if not company:
        raise HTTPException(404, f"Stock {market}:{symbol} not found")
    return repo.list_documents(company["id"])

@app.post("/documents/{market}/{symbol}")
def ingest_document(market: str, symbol: str, req: DocumentIngestRequest):
    company = repo.get_company(market, symbol)
    if not company:
        raise HTTPException(404, f"Stock {market}:{symbol} not found")
    doc_id = repo.add_document(
        company_id=company["id"],
        document_type=req.document_type,
        source_name=req.source_name,
        source_url=req.source_url,
        title=req.title,
        reporting_period=req.reporting_period,
        raw_content=req.raw_content
    )
    return {"saved": True, "document_id": doc_id}
