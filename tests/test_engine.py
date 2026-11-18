from core.engine import Stock,eligible,assess
def mk(m,p,c): return Stock(symbol="X",company_name="Test",market=m,exchange="NSE",currency=c,price=p)
def test_thresholds():
    assert eligible(mk("India",99.9,"INR"))[0]
    assert not eligible(mk("India",100,"INR"))[0]
    assert eligible(mk("USA",9.9,"USD"))[0]
    assert eligible(mk("Singapore",9.9,"SGD"))[0]
def test_no_evidence_not_growth():
    s=mk("India",20,"INR")
    assert assess(s,[])["classification"]=="Insufficient Evidence"
