from fastapi import FastAPI, HTTPException
from core.engine import Stock, Evidence, eligible, assess
app=FastAPI(title="PennyMind Global API",version="0.1.0")
STOCKS={}
EVIDENCE={}
@app.get("/health")
def health(): return {"status":"ok","service":"pennymind-global"}
@app.post("/stocks")
def add_stock(stock:Stock):
    key=f"{stock.market}:{stock.symbol}"; STOCKS[key]=stock; return {"saved":True,"key":key}
@app.get("/stocks")
def stocks(market:str|None=None):
    return [s.model_dump() for s in STOCKS.values() if market is None or s.market==market]
@app.post("/stocks/{market}/{symbol}/evidence")
def add_evidence(market:str,symbol:str,item:Evidence):
    key=f"{market}:{symbol}"
    if key not in STOCKS: raise HTTPException(404,"Stock not found")
    EVIDENCE.setdefault(key,[]).append(item); return {"saved":True}
@app.get("/scan")
def scan(market:str|None=None):
    out=[]
    for key,s in STOCKS.items():
        if market and s.market!=market: continue
        if eligible(s)[0]: out.append(assess(s,EVIDENCE.get(key,[])))
    return out
@app.get("/stocks/{market}/{symbol}/research")
def research(market:str,symbol:str):
    key=f"{market}:{symbol}"
    if key not in STOCKS: raise HTTPException(404,"Stock not found")
    return assess(STOCKS[key],EVIDENCE.get(key,[]))
