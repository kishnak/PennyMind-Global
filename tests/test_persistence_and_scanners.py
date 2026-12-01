import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from backend.main import app
from core.engine import Stock, Evidence
from core.db.repository import DatabaseRepository
from scanners.price_ceiling_scanner import PriceCeilingScanner
from scanners.volume_anomaly_scanner import VolumeAnomalyScanner
from scanners.filing_watcher import FilingWatcherScanner
from scanners.runner import ScannerOrchestrator

client = TestClient(app)

def test_database_crud(tmp_path: Path):
    test_db = tmp_path / "test_pennymind.db"
    repo = DatabaseRepository(test_db)
    
    # 1. Upsert company
    stock = Stock(
        symbol="TESTCO",
        company_name="Test Company Ltd",
        market="India",
        exchange="NSE",
        currency="INR",
        price=45.50,
        market_cap=500000000,
        avg_daily_value=2500000
    )
    cid = repo.upsert_company(stock)
    assert cid > 0
    
    fetched = repo.get_company("India", "TESTCO")
    assert fetched is not None
    assert fetched["company_name"] == "Test Company Ltd"
    assert fetched["price"] == 45.50

    # 2. Add document with checksum
    doc_id = repo.add_document(
        company_id=cid,
        document_type="Quarterly Results",
        source_name="NSE Filing",
        source_url="https://nseindia.com/filing/123",
        title="Q1 Audited Results",
        reporting_period="2024-Q1",
        raw_content="Revenue up 35%, net profit doubled."
    )
    assert doc_id > 0
    docs = repo.list_documents(cid)
    assert len(docs) == 1
    assert docs[0]["checksum_sha256"] is not None

    # 3. Add evidence
    ev = Evidence(
        stock_symbol="TESTCO",
        category="financial",
        title="Revenue Surges 35%",
        summary="Topline growth demonstrated across all units",
        source_name="NSE Filing",
        source_url="https://nseindia.com/filing/123",
        polarity="positive",
        verification="official",
        materiality=4
    )
    ev_id = repo.add_evidence("India", ev, document_id=doc_id)
    assert ev_id > 0
    ev_list = repo.get_evidence_for_company(cid)
    assert len(ev_list) == 1

    # 4. Review Queue lifecycle
    rid = repo.enqueue_review("India", "TESTCO", "Sudden 35% topline jump", "high")
    assert rid > 0
    queue = repo.list_review_queue(status="pending")
    assert any(q["id"] == rid for q in queue)

    # Update review status
    repo.update_review_status(rid, "accepted", "Confirmed with primary filing")
    queue_pending = repo.list_review_queue(status="pending")
    assert not any(q["id"] == rid for q in queue_pending)
    queue_accepted = repo.list_review_queue(status="accepted")
    assert any(q["id"] == rid for q in queue_accepted)

def test_price_ceiling_scanner():
    scanner = PriceCeilingScanner()
    stocks = [
        Stock(symbol="VALID", company_name="Normal Co", market="India", exchange="NSE", currency="INR", price=50.0),
        Stock(symbol="EXPENSIVE", company_name="High Co", market="India", exchange="NSE", currency="INR", price=105.0),
        Stock(symbol="GRADUATING", company_name="Breakout Co", market="USA", exchange="NASDAQ", currency="USD", price=9.50),
        Stock(symbol="SUBPENNY", company_name="Penny Co", market="USA", exchange="OTC", currency="USD", price=0.08)
    ]
    alerts = scanner.scan(stocks)
    
    # EXPENSIVE should trigger ceiling breach
    breach = next((a for a in alerts if a.symbol == "EXPENSIVE"), None)
    assert breach is not None
    assert breach.severity == "warning"
    assert "Exceeds Price Ceiling" in breach.title

    # GRADUATING should trigger near-ceiling alert
    grad = next((a for a in alerts if a.symbol == "GRADUATING"), None)
    assert grad is not None
    assert grad.severity == "info"
    assert "Potential Universe Graduation" in grad.title

    # SUBPENNY should trigger critical delisting risk alert
    sub = next((a for a in alerts if a.symbol == "SUBPENNY"), None)
    assert sub is not None
    assert sub.severity == "critical"
    assert "Sub-Penny" in sub.title

def test_volume_anomaly_scanner():
    scanner = VolumeAnomalyScanner(spike_multiplier=3.0)
    stocks = [
        Stock(symbol="SURGE", company_name="Hot Co", market="India", exchange="NSE", currency="INR", price=10.0, avg_daily_value=1000000),
        Stock(symbol="DRY", company_name="Quiet Co", market="USA", exchange="NASDAQ", currency="USD", price=5.0, avg_daily_value=500000),
        Stock(symbol="NORMAL", company_name="Calm Co", market="USA", exchange="NASDAQ", currency="USD", price=2.0, avg_daily_value=100000)
    ]
    # Current turnovers
    turnovers = {
        "India:SURGE": 4500000.0,  # 4.5x average (Surge)
        "USA:DRY": 25000.0,        # 0.05x average (Dry-up)
        "USA:NORMAL": 110000.0     # 1.1x average (Normal)
    }
    alerts = scanner.scan(stocks, current_traded_values=turnovers)
    
    surge_alert = next((a for a in alerts if a.symbol == "SURGE"), None)
    assert surge_alert is not None
    assert "Volume Anomaly" in surge_alert.title or "Volume Surge" in surge_alert.title

    dry_alert = next((a for a in alerts if a.symbol == "DRY"), None)
    assert dry_alert is not None
    assert "Liquidity Dry-up" in dry_alert.title

def test_scanner_api_endpoints():
    # 1. Run scanners endpoint
    r = client.get("/scanners/run?auto_enqueue=true")
    assert r.status_code == 200
    data = r.json()
    assert "total_scanned" in data
    assert "alerts" in data
    assert data["total_scanned"] >= 5

    # 2. Review queue endpoint
    rq = client.get("/review-queue")
    assert rq.status_code == 200
    queue = rq.json()
    assert len(queue) >= 1
    sample_id = queue[0]["id"]

    # 3. Patch review queue status
    patch_res = client.patch(f"/review-queue/{sample_id}", json={
        "status": "reviewing",
        "notes": "Reviewed in test suite"
    })
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "reviewing"

    # 4. Ingest and list documents
    doc_res = client.post("/documents/India/SUZLON", json={
        "document_type": "Annual Report",
        "source_name": "NSE Disclosures",
        "source_url": "https://nseindia.com/docs/suzlon_ar.pdf",
        "title": "Suzlon Integrated Annual Report FY2024",
        "reporting_period": "FY2024",
        "raw_content": "Company achieved positive net cash status and 1.1GW backlog."
    })
    assert doc_res.status_code == 200
    assert doc_res.json()["saved"] is True

    docs_list = client.get("/documents/India/SUZLON")
    assert docs_list.status_code == 200
    assert len(docs_list.json()) >= 1
