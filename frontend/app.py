from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st
import pandas as pd
from core.engine import Stock, Evidence, eligible, assess
from core.db.repository import get_repo
from scanners.runner import ScannerOrchestrator

st.set_page_config(
    page_title="PennyMind Global | Autonomous Research Intelligence",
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
    .badge-critical {
        background-color: #ef4444;
        color: white;
        padding: 2px 8px;
        border-radius: 8px;
        font-weight: bold;
        font-size: 0.8em;
    }
    .badge-warning {
        background-color: #f59e0b;
        color: white;
        padding: 2px 8px;
        border-radius: 8px;
        font-weight: bold;
        font-size: 0.8em;
    }
</style>
""", unsafe_allow_html=True)

repo = get_repo()
repo.seed_default_data_if_empty()

# Header
st.title("💎 PennyMind Global")
st.subheader("Autonomous Research Intelligence & Continuous Microcap Discovery")
st.caption("Coverage Universe: India (< ₹100) · USA (< $10) · Singapore (< S$10)")

# Sidebar Controls
with st.sidebar:
    st.header("⚙️ Universe Controls")
    selected_market = st.selectbox("Filter Market", ["All Markets", "India", "USA", "Singapore"])
    
    st.markdown("---")
    st.subheader("Automated Discovery")
    if st.button("🚀 Run Live Scanners", use_container_width=True):
        orch = ScannerOrchestrator(repo=repo)
        scan_output = orch.run_all(auto_enqueue_review=True)
        st.session_state["last_scanner_run"] = scan_output
        st.success(f"Scanned {scan_output['total_scanned']} stocks. Found {scan_output['alerts_count']} alerts!")
        st.rerun()

    st.markdown("---")
    st.subheader("Import Universe")
    uploaded_file = st.file_uploader("Upload Universe CSV", type=["csv"])
    if uploaded_file is not None:
        try:
            df = pd.read_csv(uploaded_file).fillna("")
            for row in df.to_dict("records"):
                clean_row = {
                    k: (float(v) if k in ("price", "market_cap", "avg_daily_value", "free_float_pct") and v != "" else v if v != "" else None)
                    for k, v in row.items() if k in Stock.model_fields
                }
                stock = Stock(**clean_row)
                repo.upsert_company(stock)
            st.success("Universe uploaded and persisted to database!")
            st.rerun()
        except Exception as e:
            st.error(f"Error parsing CSV: {e}")
            
    if st.button("🔄 Reseed Default Universe", use_container_width=True):
        with repo._get_conn() as conn:
            conn.execute("DELETE FROM review_queue;")
            conn.execute("DELETE FROM research_runs;")
            conn.execute("DELETE FROM evidence_items;")
            conn.execute("DELETE FROM documents;")
            conn.execute("DELETE FROM companies;")
            conn.commit()
        repo.seed_default_data_if_empty()
        st.success("Database reseeded to baseline state.")
        st.rerun()

# Fetch active companies from persistent DB
db_companies = repo.list_companies(market=selected_market)
stocks_list = [
    Stock(**{k: v for k, v in c.items() if k in Stock.model_fields and v is not None})
    for c in db_companies
]

# Run scanner assessment
scan_results = []
for c, s in zip(db_companies, stocks_list):
    is_ok, reason = eligible(s)
    if is_ok:
        ev_list = repo.get_evidence_for_company(c["id"])
        assessment = assess(s, ev_list)
        assessment["company_id"] = c["id"]
        scan_results.append(assessment)

scan_results.sort(key=lambda x: x["overall_score"], reverse=True)

# Fetch review queue items
review_items = repo.list_review_queue()
pending_reviews = [r for r in review_items if r["status"] == "pending"]

# Top KPI row
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Tracked Securities", len(db_companies))
c2.metric("Screen Qualified", len(scan_results))
c3.metric("Review Queue (Pending)", len(pending_reviews), delta=f"{len(review_items)} total", delta_color="normal")
c4.metric("Emerging Growth", sum(1 for r in scan_results if r["classification"] == "Emerging Growth Candidate"))
c5.metric("Distress / Delisting", sum(1 for r in scan_results if r["classification"] == "Distress / Delisting Risk"), delta_color="inverse")

# Main Content Tabs
tab_feed, tab_scanners, tab_scan, tab_dossier, tab_add_evidence, tab_methodology = st.tabs([
    "🔔 Research Intelligence Feed",
    "📡 Live Scanners & Watchers",
    "📊 Global Market Scanner",
    "📑 Company Research Dossier",
    "➕ Register Evidence & Documents",
    "🧠 Classification Framework"
])

# ----------------- TAB 1: RESEARCH INTELLIGENCE FEED -----------------
with tab_feed:
    st.subheader("Autonomous Review Queue & Material Findings")
    st.caption("Items discovered by autonomous scanners requiring human review before accepting research conclusions.")

    status_filter = st.radio("Filter Review Status:", ["All", "pending", "reviewing", "accepted", "rejected", "needs_more_evidence"], horizontal=True)
    filtered_queue = review_items if status_filter == "All" else [r for r in review_items if r["status"] == status_filter]

    if filtered_queue:
        for item in filtered_queue:
            with st.container():
                st.markdown(f"""
                <div class="metric-card">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <h4 style="margin:0;">{item['company_name']} ({item['symbol']}) · <span style="font-size:0.8em; color:#9ca3af;">{item['market']} · {item['exchange']}</span></h4>
                        <span class="{'badge-critical' if item['priority']=='critical' else 'badge-warning'}">{item['priority'].upper()}</span>
                    </div>
                    <p style="margin:8px 0; color:#e2e8f0;"><strong>Trigger:</strong> {item['trigger_reason']}</p>
                    <p style="margin:4px 0; font-size:0.9em; color:#94a3b8;">{item['notes'] or 'No analyst notes recorded.'}</p>
                    <div style="margin-top:10px; font-size:0.8em; color:#64748b;">Logged at: {item['created_at']} · Status: <strong>{item['status'].upper()}</strong></div>
                </div>
                """, unsafe_allow_html=True)
                
                # Interactive Action Bar
                col_btn1, col_btn2, col_btn3, col_btn4 = st.columns(4)
                if col_btn1.button("✅ Accept Finding", key=f"acc_{item['id']}"):
                    repo.update_review_status(item['id'], "accepted", "Accepted by analyst")
                    st.rerun()
                if col_btn2.button("🔍 Mark Reviewing", key=f"rev_{item['id']}"):
                    repo.update_review_status(item['id'], "reviewing", "In-depth investigation in progress")
                    st.rerun()
                if col_btn3.button("❓ Needs More Evidence", key=f"nme_{item['id']}"):
                    repo.update_review_status(item['id'], "needs_more_evidence", "Awaiting primary filing verification")
                    st.rerun()
                if col_btn4.button("❌ Reject / Dismiss", key=f"rej_{item['id']}"):
                    repo.update_review_status(item['id'], "rejected", "False positive or noise")
                    st.rerun()
                st.markdown("---")
    else:
        st.info(f"No review items matching status '{status_filter}'.")

# ----------------- TAB 2: LIVE SCANNERS & WATCHERS -----------------
with tab_scanners:
    st.subheader("Autonomous Scanners & Regulatory Watchers")
    st.markdown("""
    Scanners run rule-based anomaly detection across all registered securities without waiting for human intervention:
    - **Price Ceiling Scanner**: Detects universe boundary breaches, graduation candidates, and sub-penny delisting risks.
    - **Volume Anomaly Scanner**: Identifies volume surges (>3x, >5x) and sudden trading freezes (<0.15x).
    - **Regulatory Filing Watcher**: Polls SEC EDGAR & exchange feeds for new 10-K, 10-Q, 8-K, and corporate restructuring filings.
    """)
    
    orch = ScannerOrchestrator(repo=repo)
    active_alerts = orch.run_all(stocks=stocks_list, auto_enqueue_review=False)
    
    col_sc1, col_sc2, col_sc3 = st.columns(3)
    col_sc1.metric("Total Active Alerts", active_alerts["alerts_count"])
    col_sc2.metric("Critical Alerts", active_alerts["critical_count"])
    col_sc3.metric("Warning Alerts", active_alerts["warning_count"])
    
    if active_alerts["alerts"]:
        alert_rows = []
        for a in active_alerts["alerts"]:
            alert_rows.append({
                "Severity": a["severity"].upper(),
                "Market": a["market"],
                "Symbol": a["symbol"],
                "Scanner": a["scanner_name"],
                "Title": a["title"],
                "Summary": a["summary"]
            })
        st.dataframe(pd.DataFrame(alert_rows), use_container_width=True, hide_index=True)
    else:
        st.success("No scanner anomalies detected across the current universe.")

# ----------------- TAB 3: GLOBAL MARKET SCANNER -----------------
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

# ----------------- TAB 4: COMPANY RESEARCH DOSSIER -----------------
with tab_dossier:
    if scan_results:
        stock_options = [f"{r['stock']['market']} : {r['stock']['symbol']} — {r['stock']['company_name']}" for r in scan_results]
        selected_option = st.selectbox("Select Company to Inspect", stock_options)
        selected_index = stock_options.index(selected_option)
        company_data = scan_results[selected_index]
        s = company_data["stock"]
        cid = company_data["company_id"]
        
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
            
        st.markdown("### Multi-Angle Intelligence Scores")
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
                    
            # Ingested Official Documents Section
            docs = repo.list_documents(cid)
            st.subheader(f"📁 Ingested Primary Documents ({len(docs)})")
            if docs:
                for d in docs:
                    with st.expander(f"📄 {d['document_type']}: {d['title']}"):
                        st.write(f"**Source**: [{d['source_name']}]({d['source_url']}) · Period: `{d.get('reporting_period') or 'N/A'}`")
                        if d.get("checksum_sha256"):
                            st.caption(f"SHA-256: `{d['checksum_sha256'][:16]}...` (Verified)")
                        if d.get("raw_content"):
                            st.text_area("Extracted Excerpt", d["raw_content"], height=80, disabled=True, key=f"doc_{d['id']}")
            else:
                st.caption("No primary documents ingested yet.")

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

# ----------------- TAB 5: REGISTER EVIDENCE & INGEST DOCUMENTS -----------------
with tab_add_evidence:
    st.subheader("➕ Register New Intelligence or Ingest Official Documents")
    if scan_results:
        target_options = [f"{r['stock']['market']}:{r['stock']['symbol']}" for r in scan_results]
        target_stock = st.selectbox("Target Company", target_options)
        market_val, sym_val = target_stock.split(":")

        action_type = st.radio("Select Action:", ["Add Evidence Finding", "Ingest Primary Document (PDF / Filing)"], horizontal=True)

        if action_type == "Add Evidence Finding":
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
                    
                submitted = st.form_submit_button("Submit & Persist Evidence")
                if submitted:
                    if e_title and e_summary:
                        new_ev = Evidence(
                            stock_symbol=sym_val,
                            category=e_cat,
                            title=e_title,
                            summary=e_summary,
                            source_name=e_src_name or "Analyst Entry",
                            source_url=e_src_url,
                            polarity=e_pol,
                            verification=e_ver,
                            materiality=e_mat
                        )
                        repo.add_evidence(market_val, new_ev)
                        st.success(f"Added and persisted evidence to {target_stock} in SQLite database!")
                        st.rerun()
                    else:
                        st.error("Please supply at least a title and summary.")
        else:
            with st.form("form_ingest_document"):
                d_type = st.selectbox("Document Type", ["Annual Report", "Quarterly Results", "10-K", "10-Q", "8-K", "Corporate Announcement", "Investor Presentation"])
                d_title = st.text_input("Document Title (e.g. FY2024 Audited Financial Statement)")
                d_source = st.text_input("Source Authority (e.g. SEC EDGAR, NSE Corporate Filing)")
                d_url = st.text_input("Source URL", value="https://")
                d_period = st.text_input("Reporting Period (e.g. 2024-Q3, FY2024)")
                d_content = st.text_area("Extracted Document Content / Text")
                
                submitted_doc = st.form_submit_button("Ingest Document into Persistent Storage")
                if submitted_doc:
                    if d_title and d_source:
                        co = repo.get_company(market_val, sym_val)
                        if co:
                            repo.add_document(
                                company_id=co["id"],
                                document_type=d_type,
                                source_name=d_source,
                                source_url=d_url,
                                title=d_title,
                                reporting_period=d_period,
                                raw_content=d_content
                            )
                            st.success(f"Document successfully ingested for {target_stock} with SHA-256 checksum!")
                            st.rerun()
                    else:
                        st.error("Please supply document title and source authority.")

# ----------------- TAB 6: METHODOLOGY -----------------
with tab_methodology:
    st.subheader("Classification Tiers & Autonomous Engine Architecture")
    st.markdown("""
    PennyMind combines deterministic rule-based screening with multi-angle evidentiary verification and background scanners:
    
    1. **Emerging Growth Candidate** (Important):
       - Requires `Growth Score >= 70`, `Financial Quality >= 55`, `Governance Risk < 45`, and `Confidence >= 45%`.
       - Must show verified positive operating results, order wins, or capacity expansion from official primary filings.
    2. **Early Momentum** (Watch closely):
       - Shows price/volume improvement or unconfirmed positive catalysts (`Growth >= 55`).
       - Financial confirmation is incomplete or pending upcoming quarterly results.
    3. **Sleeping** (Neutral):
       - Qualified on price/exchange, but no verified growth catalyst has emerged.
    4. **Distress / Delisting Risk** (High risk):
       - Triggered when `Governance Risk >= 65` (insolvency proceedings, auditor resignation/disclaimer, SEBI/SEC/SGX regulatory action).
    5. **Insufficient Evidence** (Unverified):
       - Triggered whenever `Evidence Confidence < 45%`. Missing or obsolete data is never assumed to be good.
       
    ---
    ### Autonomous Scanners & Continuous Intelligence
    - **PriceCeilingScanner**: Evaluates hard ceilings (< ₹100, < $10, < S$10) and flags sub-penny insolvency risks.
    - **VolumeAnomalyScanner**: Detects accumulation surges (>3.0x turnover) and illiquid trading freezes (<0.15x turnover).
    - **FilingWatcherScanner**: Monitors SEC EDGAR & exchange submissions for material 10-K, 10-Q, 8-K, and corporate actions.
    - **Research Intelligence Feed**: Generates actionable review tasks with one-click analyst actions (`Accept`, `Review`, `Needs More Evidence`, `Reject`).
    """)
    st.info("PennyMind Global is an automated research prioritization tool. Microcap and penny stocks carry high volatility and illiquidity risks. Always verify primary filings.")
