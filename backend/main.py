from pathlib import Path
from contextlib import asynccontextmanager
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from core.engine import Stock, Evidence, eligible, assess

ROOT = Path(__file__).resolve().parents[1]
STOCKS = {}
EVIDENCE = {}

def seed_default_data():
    if STOCKS:
        return
    csv_path = ROOT / "data/universe_template.csv"
    if csv_path.exists():
        df = pd.read_csv(csv_path).fillna("")
        for row in df.to_dict("records"):
            clean_row = {
                k: (float(v) if k in ("price", "market_cap", "avg_daily_value", "free_float_pct") and v != "" else v if v != "" else None)
                for k, v in row.items() if k in Stock.model_fields
            }
            stock = Stock(**clean_row)
            STOCKS[f"{stock.market}:{stock.symbol}"] = stock
    
    # Pre-seed rich evidence illustrating all 5 classification tiers
    seed_evidence = [
        # 1. SUZLON (Emerging Growth Candidate)
        Evidence(
            stock_symbol="SUZLON", category="financial",
            title="Q2 Net Profit Surges 200% YoY",
            summary="Revenue up 48% YoY, EBITDA margins expanded to 14.2% on record deliveries.",
            source_name="NSE Corporate Disclosure", source_url="https://www.nseindia.com",
            polarity="positive", verification="official", materiality=5
        ),
        Evidence(
            stock_symbol="SUZLON", category="catalyst",
            title="1166 MW Commercial Order from NTPC",
            summary="Largest single renewable wind turbine order in corporate history.",
            source_name="Company Press Release", source_url="https://www.nseindia.com",
            polarity="positive", verification="official", materiality=5
        ),
        Evidence(
            stock_symbol="SUZLON", category="financial",
            title="Balance Sheet De-leveraged to Net Cash",
            summary="Completed debt reduction from peak ₹12,000 Cr to zero net debt.",
            source_name="BSE Audited Financials", source_url="https://www.bseindia.com",
            polarity="positive", verification="official", materiality=4
        ),
        # 2. SOUN (Early Momentum)
        Evidence(
            stock_symbol="SOUN", category="catalyst",
            title="Global Automotive In-Vehicle AI Deployment",
            summary="Expanded SoundHound Chat AI rollout across multiple European automotive brands.",
            source_name="SEC 8-K Disclosure", source_url="https://www.sec.gov",
            polarity="positive", verification="official", materiality=4
        ),
        Evidence(
            stock_symbol="SOUN", category="financial",
            title="Q3 Revenue Increased 89% YoY",
            summary="Topline accelerated to $25.1M driven by enterprise voice subscriptions.",
            source_name="SEC 10-Q Filing", source_url="https://www.sec.gov",
            polarity="positive", verification="official", materiality=4
        ),
        Evidence(
            stock_symbol="SOUN", category="financial",
            title="Negative Operating Cash Flow & Net Losses",
            summary="Company continues to report quarterly operating losses as R&D spending remains high.",
            source_name="SEC 10-Q Filing", source_url="https://www.sec.gov",
            polarity="negative", verification="official", materiality=3
        ),
        # 3. IDEA (Sleeping)
        Evidence(
            stock_symbol="IDEA", category="financial",
            title="Stagnant ARPU Growth & Legacy Debt",
            summary="High AGR dues and outstanding bank obligations constrain capital expenditure.",
            source_name="NSE Disclosures", source_url="https://www.nseindia.com",
            polarity="negative", verification="official", materiality=4
        ),
        Evidence(
            stock_symbol="IDEA", category="market",
            title="Ongoing Equity Dilution Pressure",
            summary="Significant equity conversions and vendor debt settlements dilute existing equity float.",
            source_name="BSE Regulatory Filings", source_url="https://www.bseindia.com",
            polarity="negative", verification="official", materiality=3
        ),
        # 4. 541 Ezra Holdings (Distress / Delisting Risk)
        Evidence(
            stock_symbol="541", category="legal",
            title="Insolvency Proceedings & Judicial Management",
            summary="Company filed for Chapter 11 restructuring; judicial management ongoing in Singapore.",
            source_name="SGX Regulatory Announcement", source_url="https://www.sgx.com",
            polarity="negative", verification="official", materiality=5
        ),
        Evidence(
            stock_symbol="541", category="governance",
            title="Auditor Disclaimer of Opinion & Trading Suspension",
            summary="Auditors issued disclaimer due to going-concern uncertainties; shares suspended.",
            source_name="SGX Company Disclosures", source_url="https://www.sgx.com",
            polarity="negative", verification="official", materiality=5
        ),
        Evidence(
            stock_symbol="541", category="financial",
            title="Severe Negative Equity & Debt Default",
            summary="Total liabilities exceed total assets with severe liquidity distress.",
            source_name="SGX Annual Report", source_url="https://www.sgx.com",
            polarity="negative", verification="official", materiality=5
        ),
        # 5. AWG A-Sonic Aerospace (Insufficient Evidence)
        Evidence(
            stock_symbol="AWG", category="filing",
            title="Notice of Annual General Meeting",
            summary="Routine AGM announcement; minimal new business growth information provided.",
            source_name="SGX Announcement", source_url="https://www.sgx.com",
            polarity="neutral", verification="official", materiality=1
        )
    ]
    for ev in seed_evidence:
        # Match symbol to stock key
        for key, s in STOCKS.items():
            if s.symbol == ev.stock_symbol:
                EVIDENCE.setdefault(key, []).append(ev)

@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_default_data()
    yield

# Pre-seed on module import as well
seed_default_data()

app = FastAPI(
    title="PennyMind Global API",
    version="0.2.0",
    description="Global Penny Stock Intelligence API covering India (< ₹100), USA (< $10), and Singapore (< S$10)",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "pennymind-global",
        "stocks_loaded": len(STOCKS),
        "evidence_count": sum(len(evs) for evs in EVIDENCE.values())
    }

@app.post("/stocks")
def add_stock(stock: Stock):
    key = f"{stock.market}:{stock.symbol}"
    STOCKS[key] = stock
    return {"saved": True, "key": key}

@app.get("/stocks")
def get_stocks(market: str | None = None):
    return [s.model_dump() for s in STOCKS.values() if market is None or s.market.lower() == market.lower()]

@app.post("/stocks/{market}/{symbol}/evidence")
def add_evidence(market: str, symbol: str, item: Evidence):
    # Case-insensitive lookup
    matched_key = None
    for k in STOCKS.keys():
        if k.lower() == f"{market}:{symbol}".lower():
            matched_key = k
            break
    if not matched_key:
        raise HTTPException(404, f"Stock {market}:{symbol} not found")
    EVIDENCE.setdefault(matched_key, []).append(item)
    return {"saved": True, "evidence_count": len(EVIDENCE[matched_key])}

@app.get("/scan")
def scan(market: str | None = None):
    out = []
    for key, s in STOCKS.items():
        if market and s.market.lower() != market.lower():
            continue
        is_ok, _ = eligible(s)
        if is_ok:
            out.append(assess(s, EVIDENCE.get(key, [])))
    # Sort descending by overall_score
    out.sort(key=lambda x: x["overall_score"], reverse=True)
    return out

@app.get("/stocks/{market}/{symbol}/research")
def research(market: str, symbol: str):
    matched_key = None
    for k in STOCKS.keys():
        if k.lower() == f"{market}:{symbol}".lower():
            matched_key = k
            break
    if not matched_key:
        raise HTTPException(404, f"Stock {market}:{symbol} not found")
    return assess(STOCKS[matched_key], EVIDENCE.get(matched_key, []))

@app.post("/seed")
def reseed():
    STOCKS.clear()
    EVIDENCE.clear()
    seed_default_data()
    return {"reseeded": True, "stocks": len(STOCKS), "evidence": sum(len(v) for v in EVIDENCE.values())}
