from pathlib import Path
import yaml
from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
def config():
    return yaml.safe_load((ROOT / "config/settings.yaml").read_text())

class Stock(BaseModel):
    symbol: str
    company_name: str
    market: Literal["India", "USA", "Singapore"]
    exchange: str
    currency: str
    price: float = Field(gt=0)
    market_cap: Optional[float] = None
    avg_daily_value: Optional[float] = None
    free_float_pct: Optional[float] = None
    sector: Optional[str] = None
    isin_or_cik: Optional[str] = None
    website: Optional[str] = None
    source_url: Optional[str] = None

class Evidence(BaseModel):
    stock_symbol: str
    category: Literal["financial","filing","news","legal","market","governance","catalyst"]
    title: str
    summary: str
    source_name: str
    source_url: str
    polarity: Literal["positive","negative","neutral","contradictory"] = "neutral"
    verification: Literal["official","reputable_secondary","unverified"] = "unverified"
    materiality: int = Field(default=1, ge=1, le=5)
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

def eligible(stock):
    cfg = config()
    ceiling = cfg["markets"][stock.market]["price_ceiling"]
    if stock.price >= ceiling:
        return False, f"Price must be below {ceiling} {stock.currency}"
    if "OTC" in stock.exchange.upper() and not cfg["screening"]["include_otc"]:
        return False, "OTC disabled"
    if ("SME" in stock.exchange.upper() or "CATALIST" in stock.exchange.upper()) and not cfg["screening"]["include_sme"]:
        return False, "SME/Catalist disabled"
    if stock.avg_daily_value is not None and stock.avg_daily_value < cfg["screening"]["min_avg_daily_value"]:
        return False, "Below minimum traded value"
    if stock.market_cap is not None and stock.market_cap < cfg["screening"]["min_market_cap"]:
        return False, "Below minimum market cap"
    return True, "Pass"

def assess(stock, evidence):
    def val(e):
        return (1 if e.verification == "official" else .65 if e.verification == "reputable_secondary" else .25) * e.materiality
    positives = [e for e in evidence if e.polarity == "positive"]
    negatives = [e for e in evidence if e.polarity in ("negative","contradictory")]
    growth = max(0,min(100,50 + sum(val(e)*5 for e in positives if e.category in ("financial","catalyst","news")) - sum(val(e)*7 for e in negatives)))
    financial = max(0,min(100,50 + sum(val(e)*5 for e in positives if e.category == "financial") - sum(val(e)*7 for e in negatives if e.category == "financial")))
    gov_risk = max(0,min(100, sum(val(e)*12 for e in negatives if e.category in ("governance","legal"))))
    liquidity = 50
    risks = []
    if stock.avg_daily_value is None: risks.append("Liquidity data missing")
    elif stock.avg_daily_value < 100000: liquidity -= 25; risks.append("Low traded value; exit may be difficult")
    if stock.free_float_pct is not None and stock.free_float_pct < 10: liquidity -= 15; risks.append("Low free float")
    if stock.market_cap is None: risks.append("Market capitalization unavailable")
    confidence = min(100, len(evidence)*8 + sum(e.verification=="official" for e in evidence)*8 + len({e.source_name for e in evidence})*5)
    if confidence < 45: label = "Insufficient Evidence"
    elif gov_risk >= 65: label = "Distress / Delisting Risk"
    elif growth >= 70 and financial >= 55 and gov_risk < 45: label = "Emerging Growth Candidate"
    elif growth >= 55: label = "Early Momentum"
    else: label = "Sleeping"
    overall = .30*growth + .25*financial + .20*(100-gov_risk) + .15*max(0,liquidity) + .10*confidence
    rationale = ["Scores summarize loaded evidence; they do not predict future returns."]
    if not evidence: rationale.append("No company-specific evidence loaded.")
    if any(e.polarity in ("negative","contradictory") for e in evidence): rationale.append("Negative/contradictory evidence requires review.")
    if evidence and not any(e.verification=="official" for e in evidence): rationale.append("No official primary-source evidence loaded.")
    return {"stock":stock.model_dump(), "classification":label, "overall_score":round(overall,1),
      "growth_score":round(growth,1),"financial_quality_score":round(financial,1),
      "governance_risk_score":round(gov_risk,1),"market_quality_score":max(0,liquidity),
      "evidence_confidence":confidence,"rationale":rationale,"risk_flags":risks,
      "evidence":[e.model_dump(mode="json") for e in evidence]}
