from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "pennymind-global"

def test_stock_lifecycle_and_assessment():
    # Test getting pre-seeded stocks or adding a new one
    r = client.get("/scan?market=India")
    assert r.status_code == 200
    items = r.json()
    assert len(items) >= 1

    # Verify SUZLON is seeded as an Emerging Growth Candidate
    suzlon = next((item for item in items if item["stock"]["symbol"] == "SUZLON"), None)
    assert suzlon is not None
    assert suzlon["classification"] == "Emerging Growth Candidate"
    assert suzlon["overall_score"] > 70
