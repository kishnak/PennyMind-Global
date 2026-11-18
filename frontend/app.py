from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import streamlit as st, pandas as pd
from core.engine import Stock,Evidence,eligible,assess
st.set_page_config(page_title="PennyMind Global",page_icon="🔎",layout="wide")
st.title("🔎 PennyMind Global")
st.caption("Independent global penny-stock research workspace · India · USA · Singapore")
st.warning("Research prioritization only, not investment advice or a prediction. Low-priced securities may be illiquid, volatile or difficult to exit.")
if "stocks" not in st.session_state: st.session_state.stocks=[]
if "evidence" not in st.session_state: st.session_state.evidence={}
with st.sidebar:
    market=st.selectbox("Market",["All","India","USA","Singapore"])
    up=st.file_uploader("Upload stock universe CSV",type=["csv"])
    if up:
        try:
            df=pd.read_csv(up).fillna("")
            st.session_state.stocks=[Stock(**{k:(float(v) if k in ("price","market_cap","avg_daily_value","free_float_pct") and v!="" else v if v!="" else None) for k,v in row.items() if k in Stock.model_fields}) for row in df.to_dict("records")]
            st.success(f"Loaded {len(st.session_state.stocks)} securities")
        except Exception as ex: st.error(f"CSV error: {ex}")
    if st.button("Clear universe"): st.session_state.stocks=[]
st.caption("Configured thresholds: India < ₹100 · USA < $10 · Singapore < S$10. Edit config/settings.yaml.")
stocks=[s for s in st.session_state.stocks if market=="All" or s.market==market]
results=[]
for s in stocks:
    if eligible(s)[0]:
        results.append(assess(s,st.session_state.evidence.get(f"{s.market}:{s.symbol}",[])))
a,b,c,d=st.columns(4)
a.metric("Loaded",len(stocks)); b.metric("Price-qualified",len(results))
c.metric("Growth candidates",sum(r["classification"]=="Emerging Growth Candidate" for r in results))
d.metric("Insufficient evidence",sum(r["classification"]=="Insufficient Evidence" for r in results))
st.subheader("Scanner")
rows=[{"Market":r["stock"]["market"],"Symbol":r["stock"]["symbol"],"Company":r["stock"]["company_name"],"Exchange":r["stock"]["exchange"],"Price":f'{r["stock"]["currency"]} {r["stock"]["price"]}',"Classification":r["classification"],"Score":r["overall_score"],"Evidence confidence":r["evidence_confidence"],"Risks":"; ".join(r["risk_flags"])} for r in results]
if rows:
    table=pd.DataFrame(rows); st.dataframe(table,use_container_width=True,hide_index=True)
    st.download_button("Export scan CSV",table.to_csv(index=False),"pennymind_scan.csv","text/csv")
    selected=st.selectbox("Research a company",[f'{r["stock"]["market"]} | {r["stock"]["symbol"]} | {r["stock"]["company_name"]}' for r in results])
    r=results[[f'{x["stock"]["market"]} | {x["stock"]["symbol"]} | {x["stock"]["company_name"]}' for x in results].index(selected)]
    st.subheader(r["stock"]["company_name"])
    st.write(f'**{r["classification"]}** · Research score {r["overall_score"]}/100')
    m=st.columns(5)
    for col,label,key in zip(m,["Growth","Financial quality","Governance risk","Market quality","Evidence confidence"],["growth_score","financial_quality_score","governance_risk_score","market_quality_score","evidence_confidence"]): col.metric(label,r[key])
    for x in r["rationale"]: st.write("• "+x)
    for x in r["risk_flags"]: st.error(x)
    with st.expander("Add evidence"):
        with st.form("evidence"):
            cat=st.selectbox("Category",["financial","filing","news","legal","market","governance","catalyst"])
            title=st.text_input("Title"); summary=st.text_area("Summary"); src=st.text_input("Source name"); url=st.text_input("Direct source URL")
            pol=st.selectbox("Polarity",["positive","negative","neutral","contradictory"]); ver=st.selectbox("Verification",["official","reputable_secondary","unverified"]); mat=st.slider("Materiality",1,5,2)
            if st.form_submit_button("Save evidence") and title and url:
                e=Evidence(stock_symbol=r["stock"]["symbol"],category=cat,title=title,summary=summary,source_name=src or "User supplied",source_url=url,polarity=pol,verification=ver,materiality=mat)
                st.session_state.evidence.setdefault(f'{r["stock"]["market"]}:{r["stock"]["symbol"]}',[]).append(e)
                st.success("Added for this session. Rerun to update score.")
else: st.info("Upload a CSV universe to start. Use data/universe_template.csv as the schema.")
st.caption("MVP: evidence entered in the UI is session-only. Sample/live exchange coverage is not bundled.")
