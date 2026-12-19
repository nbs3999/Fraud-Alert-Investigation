"""Analyst UI + demo controls + dashboards. Run: .venv/bin/streamlit run app/streamlit_app.py"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import streamlit as st, pandas as pd
from copilot.config import p, load_json
from copilot.audit import Audit
from copilot.systems import Systems
from copilot.agent import Agent
from copilot.llm import LLMClient
from copilot import versioning, review, monitor

st.set_page_config(page_title="Fraud Alert Copilot", layout="wide")
@st.cache_resource
def boot():
    data = {k: load_json(p("data", "synthetic", f"{k}.json")) for k in ["merchants", "customers", "transactions", "case_notes", "alerts"]}
    audit = Audit(p("data", "runtime", "audit.sqlite")); systems = Systems(data); llm = LLMClient()
    return data, audit, systems, llm, Agent(systems, audit, llm)
data, audit, systems, llm, agent = boot()
alerts = {a["alert_id"]: a for a in data["alerts"]}
if "briefs" not in st.session_state: st.session_state.briefs = {}

with st.sidebar:
    st.header("Demo controls")
    act = versioning.active(); st.metric("Active version", act)
    c1, c2 = st.columns(2)
    if c1.button("Switch to v1"): versioning.set_active("v1", audit, "ui"); st.rerun()
    if c2.button("Switch to v2"): versioning.set_active("v2", audit, "ui"); st.rerun()
    if st.button("Rollback (pointer flip)"):
        try: st.success(f"Rolled back to {versioning.rollback(audit, 'ui rollback')}")
        except Exception as e: st.error(str(e))
    st.caption(f"history: {load_json(p('config','active_version.json'))['history']}")
    st.divider()
    out = st.checkbox("Simulate model outage (all models)")
    llm.down = {"*"} if out else set()
    tool = st.selectbox("Simulate tool failure", ["none"] + ["get_transactions", "get_device_fingerprint", "get_merchant_risk", "get_prior_case_notes", "get_velocity_features"])
    systems.failures.clear()
    if tool != "none": systems.failures[tool] = "timeout"
    st.caption("Copilot only drafts. A human signs off; no money moves.")

t_an, t_q, t_dash, t_red, t_log = st.tabs(["Analyst", "Review queue", "Dashboard", "Red-team", "Audit log"])

with t_an:
    aid = st.selectbox("Alert", list(alerts), format_func=lambda i: f"{i} | {alerts[i]['trigger_reason']} | ${alerts[i].get('amount','?')}")
    st.json({k: v for k, v in alerts[aid].items() if k not in ("ground_truth", "scenario")}, expanded=False)
    if st.button("Investigate", type="primary"):
        with st.spinner("Agent running (real model via OpenRouter, up to ~60 s)..."):
            b = agent.run(alerts[aid], versioning.load_version(versioning.active()))
        st.session_state.briefs[aid] = b; review.enqueue(audit, b)
    b = st.session_state.briefs.get(aid)
    if b:
        col = {"approve": "green", "decline": "red", "escalate": "orange"}[b["recommendation"]]
        st.markdown(f"### Recommendation: :{col}[{b['recommendation'].upper()}]")
        m = st.columns(5); m[0].metric("Version", b["version"]); m[1].metric("Source", b["source"]); m[2].metric("Model", (b["model_used"] or "rules").split("/")[-1][:22]); m[3].metric("Seconds", b["seconds"]); m[4].metric("Confidence", b.get("confidence"))
        if b["fallback_reason"]: st.warning(f"Fallback: {b['fallback_reason']}")
        st.write(b.get("rationale")); st.caption(f"Router: {b['router_reason']} | reasons: {b['decision_reasons']}")
        with st.expander("Full brief JSON"): st.json(b)
        st.subheader("Human sign-off (required)")
        who = st.text_input("Analyst", "analyst_1"); why = st.text_input("Reason", "")
        d = st.columns(3)
        for i, dec in enumerate(["approve", "decline", "escalate"]):
            if d[i].button(f"Sign off: {dec}"):
                review.sign_off(audit, aid, dec, who, why); st.success(f"Recorded {dec} (simulated; no money moves)")

with t_q:
    if st.button("Sweep timeouts (60 s -> senior queue)"): st.write("escalated:", review.sweep_timeouts(audit))
    rows = audit.db.execute("select alert_id,status,decision,analyst,created_ts from reviews").fetchall()
    st.dataframe(pd.DataFrame(rows, columns=["alert", "status", "decision", "analyst", "created_ts"]), width='stretch')
    bk = monitor.backlog(audit, time.time()); st.metric("Pending", bk["depth"]); st.metric("Oldest age (s)", bk["oldest_age_s"])
    if bk["breach"]: st.error("Backlog age over 60 s: pending alerts will be escalated to the senior queue.")

with t_dash:
    res = monitor.load_results(); st.subheader("KPIs per run (real numbers from eval/results)")
    if res:
        df = pd.DataFrame({k: v["kpis"] for k, v in res.items()}); st.dataframe(df, width='stretch')
        for tag, r in res.items():
            for sev, msg, act in monitor.kpi_alerts(r["kpis"]): (st.error if sev == "critical" else st.warning)(f"[{tag}] {msg} -> auto-correction: {act}")
        pick = st.selectbox("Threshold sweep", [k for k, v in res.items() if v.get("sweep")] or [None])
        if pick: st.dataframe(pd.DataFrame(res[pick]["sweep"]), width='stretch')
    else: st.info("Run: python3 eval/run_eval.py v1 v2")
    st.subheader("Live event counts"); st.bar_chart(pd.Series(audit.counts()))

with t_red:
    f = p("redteam", "results.json")
    if os.path.exists(f):
        rr = load_json(f); st.dataframe(pd.DataFrame(rr if isinstance(rr, list) else rr.get("results", rr)), width='stretch')
    else: st.info("Run: python3 redteam/run_redteam.py")
with t_log:
    ev = audit.events(); st.dataframe(pd.DataFrame(ev[-300:]), width='stretch')
