from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "pennymind-global"}

def test_stock_lifecycle_and_assessment():
    stock_payload = {
        "symbol": "SUZLON",
        "company_name": "Suzlon Energy Ltd",
        "market": "India",
        "exchange": "NSE",
        "currency": "INR",
        "price": 64.50,
        "market_cap": 88000000000,
        "avg_daily_value": 1500000000,
        "free_float_pct": 85.2,
        "sector": "Renewable Energy"
    }
    # Add stock
    r = client.post("/stocks", json=stock_payload)
    assert r.status_code == 200
    assert r.json()["saved"] is True

    # Scan should return the stock
    r = client.get("/scan?market=India")
    assert r.status_code == 200
    items = r.json()
    assert len(items) >= 1
    suzlon = next(item for item in items if item["stock"]["symbol"] == "SUZLON")
    assert suzlon["classification"] == "Insufficient Evidence"

    # Add official evidence
    ev = {
        "stock_symbol": "SUZLON",
        "category": "financial",
        "title": "Turnaround: Debt-free and profitability positive",
        "summary": "Reported strong revenue growth and healthy operating cash flows.",
        "source_name": "NSE Corporate Disclosure",
        "source_url": "https://www.nseindia.com",
        "polarity": "positive",
        "verification": "official",
        "materiality": 5
    }
    r = client.post("/stocks/India/SUZLON/evidence", json=ev)
    assert r.status_code == 200

    # Research endpoint
    r = client.get("/stocks/India/SUZLON/research")
    assert r.status_code == 200
    res = r.json()
    assert len(res["evidence"]) == 1
    assert res["overall_score"] > 55
