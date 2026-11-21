from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st
import pandas as pd
from core.engine import Stock, Evidence, eligible, assess

st.set_page_config(
    page_title="PennyMind Global | Penny Stock Intelligence",
    page_icon="💎",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Styling for modern fintech appearance
st.markdown("""
<style>
    .metric-card {
        background-color: #1a1e29;
        border: 1px solid #2d3748;
        border-radius: 8px;
        padding: 14px;
        margin-bottom: 10px;
    }
    .badge-growth {
        background-color: #065f46;
        color: #34d399;
        padding: 4px 10px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 0.85em;
    }
    .badge-momentum {
        background-color: #1e3a8a;
        color: #60a5fa;
        padding: 4px 10px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 0.85em;
    }
    .badge-sleeping {
        background-color: #374151;
        color: #9ca3af;
        padding: 4px 10px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 0.85em;
    }
    .badge-distress {
        background-color: #7f1d1d;
        color: #f87171;
        padding: 4px 10px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 0.85em;
    }
    .badge-unverified {
        background-color: #78350f;
        color: #fcd34d;
        padding: 4px 10px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 0.85em;
    }
</style>
""", unsafe_allow_html=True)

# Default seed initialization
def get_initial_universe():
    template_file = ROOT / "data/universe_template.csv"
    if template_file.exists():
        df = pd.read_csv(template_file).fillna("")
        return [
            Stock(**{
                k: (float(v) if k in ("price", "market_cap", "avg_daily_value", "free_float_pct") and v != "" else v if v != "" else None)
                for k, v in row.items() if k in Stock.model_fields
            }) for row in df.to_dict("records")
        ]
    return []

def get_initial_evidence():
    return {
        "India:SUZLON": [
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
            )
        ],
        "USA:SOUN": [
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
            )
        ],
        "India:IDEA": [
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
            )
        ],
        "Singapore:541": [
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
            )
        ],
        "Singapore:AWG": [
            Evidence(
                stock_symbol="AWG", category="filing",
                title="Notice of Annual General Meeting",
                summary="Routine AGM announcement; minimal new business growth information provided.",
                source_name="SGX Announcement", source_url="https://www.sgx.com",
                polarity="neutral", verification="official", materiality=1
            )
        ]
    }

if "stocks" not in st.session_state or not st.session_state.stocks:
    st.session_state.stocks = get_initial_universe()

if "evidence" not in st.session_state or not st.session_state.evidence:
    st.session_state.evidence = get_initial_evidence()

# Header
st.title("💎 PennyMind Global")
st.subheader("Global Penny Stock Intelligence · India · USA · Singapore")
st.caption("Active Discovery Limits: India < ₹100 · USA < $10 · Singapore < S$10")

# Sidebar Controls
with st.sidebar:
    st.header("⚙️ Universe Controls")
    selected_market = st.selectbox("Filter Market", ["All Markets", "India", "USA", "Singapore"])
    
    st.markdown("---")
    st.subheader("Upload Universe")
    uploaded_file = st.file_uploader("Upload Universe CSV", type=["csv"])
    if uploaded_file is not None:
        try:
            df = pd.read_csv(uploaded_file).fillna("")
            loaded_stocks = [
                Stock(**{
                    k: (float(v) if k in ("price", "market_cap", "avg_daily_value", "free_float_pct") and v != "" else v if v != "" else None)
                    for k, v in row.items() if k in Stock.model_fields
                }) for row in df.to_dict("records")
            ]
            st.session_state.stocks = loaded_stocks
            st.success(f"Loaded {len(loaded_stocks)} securities")
        except Exception as e:
            st.error(f"Error parsing CSV: {e}")
            
    if st.button("🔄 Reset to Default Universe", use_container_width=True):
        st.session_state.stocks = get_initial_universe()
        st.session_state.evidence = get_initial_evidence()
        st.rerun()

# Filter active stocks
all_stocks = st.session_state.stocks
active_market = None if selected_market == "All Markets" else selected_market
filtered_stocks = [s for s in all_stocks if active_market is None or s.market == active_market]

# Run scanner assessment
scan_results = []
for s in filtered_stocks:
    is_ok, reason = eligible(s)
    if is_ok:
        key = f"{s.market}:{s.symbol}"
        ev_list = st.session_state.evidence.get(key, [])
        scan_results.append(assess(s, ev_list))

scan_results.sort(key=lambda x: x["overall_score"], reverse=True)

# Top KPI row
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Tracked Securities", len(all_stocks))
c2.metric("Screen Qualified", len(scan_results))
c3.metric("Emerging Growth", sum(1 for r in scan_results if r["classification"] == "Emerging Growth Candidate"))
c4.metric("Early Momentum", sum(1 for r in scan_results if r["classification"] == "Early Momentum"))
c5.metric("Delisting / Distress", sum(1 for r in scan_results if r["classification"] == "Distress / Delisting Risk"), delta_color="inverse")

# Main Content Tabs
tab_scan, tab_dossier, tab_add_evidence, tab_methodology = st.tabs([
    "📊 Global Market Scanner",
    "📑 Company Research Dossier",
    "➕ Register Evidence",
    "🧠 Classification Framework"
])

with tab_scan:
    st.subheader(f"Screened Securities ({selected_market})")
    
    if scan_results:
        display_data = []
        for r in scan_results:
            s = r["stock"]
            display_data.append({
                "Market": s["market"],
                "Symbol": s["symbol"],
                "Company Name": s["company_name"],
                "Exchange": s["exchange"],
                "Price": f"{s['currency']} {s['price']:,.2f}",
                "Classification": r["classification"],
                "Score": r["overall_score"],
                "Growth": r["growth_score"],
                "Financial": r["financial_quality_score"],
                "Governance Risk": r["governance_risk_score"],
                "Confidence": f"{r['evidence_confidence']}%",
                "Evidence Count": len(r["evidence"])
            })
        
        df_display = pd.DataFrame(display_data)
        st.dataframe(df_display, use_container_width=True, hide_index=True)
        
        csv_download = df_display.to_csv(index=False)
        st.download_button(
            "📥 Download Screened Results (CSV)",
            data=csv_download,
            file_name="pennymind_scanner_export.csv",
            mime="text/csv"
        )
    else:
        st.info("No securities passed the price ceiling and liquidity filters.")

with tab_dossier:
    if scan_results:
        stock_options = [f"{r['stock']['market']} : {r['stock']['symbol']} — {r['stock']['company_name']}" for r in scan_results]
        selected_option = st.selectbox("Select Company to Inspect", stock_options)
        selected_index = stock_options.index(selected_option)
        company_data = scan_results[selected_index]
        s = company_data["stock"]
        
        st.markdown("---")
        h1, h2 = st.columns([3, 1])
        with h1:
            st.title(f"{s['company_name']} ({s['symbol']})")
            st.caption(f"Market: {s['market']} · Exchange: {s['exchange']} · Sector: {s.get('sector') or 'General'} · Price: {s['currency']} {s['price']:,.2f}")
        with h2:
            st.metric("Overall Intelligence Score", f"{company_data['overall_score']} / 100")
            badge_class = {
                "Emerging Growth Candidate": "badge-growth",
                "Early Momentum": "badge-momentum",
                "Sleeping": "badge-sleeping",
                "Distress / Delisting Risk": "badge-distress",
                "Insufficient Evidence": "badge-unverified"
            }.get(company_data["classification"], "badge-sleeping")
            st.markdown(f'<div class="{badge_class}" style="text-align:center;margin-top:5px;">{company_data["classification"]}</div>', unsafe_allow_html=True)
            
        st.markdown("### Multi-Angle Scores")
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Growth Score", f"{company_data['growth_score']} / 100")
        m2.metric("Financial Quality", f"{company_data['financial_quality_score']} / 100")
        m3.metric("Governance Risk", f"{company_data['governance_risk_score']} / 100", delta_color="inverse")
        m4.metric("Market Quality", f"{company_data['market_quality_score']} / 100")
        m5.metric("Evidence Confidence", f"{company_data['evidence_confidence']}%")
        
        col_eval, col_evidence = st.columns([1, 1])
        with col_eval:
            st.subheader("💡 Evaluation Rationale & Warnings")
            for r in company_data["rationale"]:
                st.info(r)
            if company_data["risk_flags"]:
                st.subheader("⚠️ Risk Flags")
                for rf in company_data["risk_flags"]:
                    st.error(rf)
                    
        with col_evidence:
            st.subheader(f"📜 Registered Evidence ({len(company_data['evidence'])})")
            if company_data["evidence"]:
                for idx, ev in enumerate(company_data["evidence"], 1):
                    with st.expander(f"#{idx} [{ev['polarity'].upper()}] {ev['title']} ({ev['category']})"):
                        st.write(f"**Summary**: {ev['summary']}")
                        st.write(f"**Source**: [{ev['source_name']}]({ev['source_url']}) · **Verification**: `{ev['verification']}` · **Materiality**: {ev['materiality']}/5")
            else:
                st.warning("No verified evidence items recorded yet. Classification defaulted to Insufficient Evidence.")
    else:
        st.info("No companies available.")

with tab_add_evidence:
    st.subheader("➕ Register New Intelligence / Document Evidence")
    if scan_results:
        target_options = [f"{r['stock']['market']}:{r['stock']['symbol']}" for r in scan_results]
        target_stock = st.selectbox("Target Company", target_options)
        
        with st.form("form_add_evidence"):
            e_cat = st.selectbox("Category", ["financial", "catalyst", "filing", "legal", "governance", "news", "market"])
            e_title = st.text_input("Evidence Headline / Title")
            e_summary = st.text_area("Detailed Evidence Summary / Finding")
            e_src_name = st.text_input("Source Name (e.g. NSE Announcement, SEC 10-Q, Reuters)")
            e_src_url = st.text_input("Source URL", value="https://")
            
            c_pol, c_ver, c_mat = st.columns(3)
            with c_pol:
                e_pol = st.selectbox("Polarity", ["positive", "negative", "neutral", "contradictory"])
            with c_ver:
                e_ver = st.selectbox("Verification", ["official", "reputable_secondary", "unverified"])
            with c_mat:
                e_mat = st.slider("Materiality (1: minor, 5: transformational)", 1, 5, 3)
                
            submitted = st.form_submit_button("Submit & Recalculate Intelligence Score")
            if submitted:
                if e_title and e_summary:
                    new_ev = Evidence(
                        stock_symbol=target_stock.split(":")[1],
                        category=e_cat,
                        title=e_title,
                        summary=e_summary,
                        source_name=e_src_name or "Analyst Entry",
                        source_url=e_src_url,
                        polarity=e_pol,
                        verification=e_ver,
                        materiality=e_mat
                    )
                    st.session_state.evidence.setdefault(target_stock, []).append(new_ev)
                    st.success(f"Added evidence to {target_stock}! Refreshing scores...")
                    st.rerun()
                else:
                    st.error("Please supply at least a title and summary.")

with tab_methodology:
    st.subheader("Classification Tiers & Scoring Logic")
    st.markdown("""
    PennyMind uses deterministic evidence scoring combined with multi-angle verification to prevent hallucinations:
    
    1. **Emerging Growth Candidate** (Important):
       - Requires `Growth Score >= 70`, `Financial Quality >= 55`, `Governance Risk < 45`, and `Confidence >= 45%`.
       - Must show verified positive operating results, order wins, or capacity expansion from official filings.
    2. **Early Momentum** (Watch closely):
       - Shows price/volume improvement or unconfirmed positive catalysts (`Growth >= 55`).
       - Financial confirmation is incomplete or pending upcoming quarterly results.
    3. **Sleeping** (Neutral):
       - Qualified on price/exchange, but no verified growth catalyst has emerged.
    4. **Distress / Delisting Risk** (High risk):
       - Triggered when `Governance Risk >= 65` (insolvency proceedings, auditor resignation/disclaimer, SEBI/SEC/SGX regulatory action).
    5. **Insufficient Evidence** (Unverified):
       - Triggered whenever `Evidence Confidence < 45%`. Missing or obsolete data is never assumed to be good.
    """)
    st.info("Research prioritization only. Microcap securities are volatile and illiquid. Always review primary filings before acting.")
