# PennyMind Global
Independent global small-cap/penny-stock research workspace. This repository is separate from TradeMind and does not import, modify, or depend on it.

**MVP status:** working Streamlit UI, FastAPI API, CSV universe import, transparent deterministic scoring/classification, evidence register, SEC EDGAR adapter and yfinance market-data helper. Not a complete exchange-wide live scanner. Exchange instrument masters, licensed feeds, jurisdiction-specific filings and production scheduling must be configured before relying on coverage.

## Run
Python 3.11+
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run frontend/app.py
# separate terminal:
uvicorn backend.main:app --reload
```
UI: http://localhost:8501 · API docs: http://localhost:8000/docs

Upload CSV using `data/universe_template.csv`. Required: symbol, company_name, market (India/USA/Singapore), exchange, currency, price. Optional: market_cap, avg_daily_value, free_float_pct, sector, isin_or_cik, website, source_url.

Price ceilings: INR 100, USD 10, SGD 10 (editable in config/settings.yaml). Price is only a discovery filter, not a definition of company size. OTC, SME and Catalist securities must remain separately risk-labelled.

Classifications: Emerging Growth Candidate, Early Momentum, Sleeping, Distress / Delisting Risk, Insufficient Evidence. Scores are research prioritization indicators, not probabilities or forecasts. Missing data lowers confidence. Negative and contradictory evidence must be retained.

## Data source reality
- USA: SEC EDGAR adapter works when a valid CIK is supplied; follow SEC fair-access rules and set a truthful User-Agent. yfinance is a convenience adapter, not exchange-authoritative or guaranteed licensed for production.
- India: connect authorized NSE/BSE feeds and corporate filings; sample CSV only until configured.
- Singapore: connect SGX announcements and ACRA data; some company documents may require payment/access.
- News: configure licensed feeds/RSS sources; verify relevance and publication dates.

No broker execution or buy/sell orders. Do not scrape against site terms, bypass controls, or commercialize recommendations without qualified compliance review in each jurisdiction. Penny/micro-cap securities can be illiquid, volatile, manipulated, suspended or impossible to exit at displayed prices.

## Next production steps
1. Authorized complete exchange instrument masters, including delisted/halted status.
2. Corporate-action-adjusted historical prices and reliable liquidity/spread data.
3. Official filings ingestion for NSE/BSE, SEC and SGX, retaining originals and citations.
4. Document extraction, contradiction checks, human review, source freshness and provenance.
5. PostgreSQL, scheduled jobs, authentication, alerts, monitoring and backups.
6. Historical evaluation including delisted securities to avoid survivorship bias.
