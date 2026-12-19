"""Fraud-Alert Investigation Copilot: analyst UI + all 10 architecture layers.
Run: .venv/bin/streamlit run app/streamlit_app.py
The copilot only drafts. A human signs off. No money moves. All data is synthetic."""
import sys, os, time, json, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import streamlit as st, pandas as pd
from collections import Counter, defaultdict
from copilot.config import p, load_json
from copilot.audit import Audit
from copilot.systems import Systems
from copilot.agent import Agent
from copilot.llm import LLMClient
from copilot.router import route
from copilot import versioning, review, monitor

st.set_page_config(page_title="Fraud Alert Copilot", page_icon="🛡️", layout="wide")
TOOLS = ["get_transactions", "get_device_fingerprint", "get_merchant_risk", "get_prior_case_notes", "get_velocity_features"]
FN, FP = "false_negative_rate (fraud approved)", "false_positive_rate (legit declined)"

@st.cache_resource
def boot():
    data = {k: load_json(p("data", "synthetic", f"{k}.json")) for k in ["merchants", "customers", "transactions", "case_notes", "alerts"]}
    audit = Audit(p("data", "runtime", "audit.sqlite")); systems = Systems(data); llm = LLMClient()
    return data, audit, systems, llm, Agent(systems, audit, llm)
data, audit, systems, llm, agent = boot()
alerts = {a["alert_id"]: a for a in data["alerts"]}
ss = st.session_state
ss.setdefault("briefs", {})

def run_script(args, env=None):
    e = dict(os.environ, **(env or {}))
    r = subprocess.run([sys.executable] + args, cwd=ROOT, capture_output=True, text=True, env=e, timeout=900)
    return (r.stdout + r.stderr)[-3000:]

def vlabel(b): return {"approve": "green", "decline": "red", "escalate": "orange"}.get(b, "gray")

# ---------------- sidebar: demo controls ----------------
with st.sidebar:
    st.title("🛡️ Fraud Copilot")
    st.caption("Draft only. Human signs off. No money moves. Synthetic data.")
    act = versioning.active(); st.metric("Active version", act)
    c1, c2 = st.columns(2)
    if c1.button("Use v1", width='stretch'): versioning.set_active("v1", audit, "ui"); st.rerun()
    if c2.button("Use v2", width='stretch'): versioning.set_active("v2", audit, "ui"); st.rerun()
    if st.button("⏪ Rollback (pointer flip)", width='stretch'):
        try: st.success(f"Rolled back to {versioning.rollback(audit, 'ui rollback')}"); st.rerun()
        except Exception as e: st.error(str(e))
    st.caption(f"history: {load_json(p('config', 'active_version.json'))['history']}")
    st.divider(); st.subheader("Failure injection")
    out = st.checkbox("Model outage (all models down)"); llm.down = {"*"} if out else set()
    tool = st.selectbox("Tool timeout", ["none"] + TOOLS); systems.failures.clear()
    if tool != "none": systems.failures[tool] = "timeout"
    if out or tool != "none": st.warning("Failure injected: expect source = fallback")
    st.divider(); st.caption("Models: OpenRouter free open-weights. Router: low = nemotron-nano, high = nemotron-ultra, then rules fallback.")

tabs = st.tabs(["🏠 Overview", "🔍 Analyst", "⏱ Human review", "🔌 Systems & events", "🧪 Test execution",
                "📊 Results", "🧠 Knowledge & data", "👁 Observability", "✅ LLM eval", "📈 Live dashboard"])
t_over, t_an, t_rev, t_sys, t_test, t_res, t_know, t_obs, t_llm, t_dash = tabs
R = monitor.load_results()
real = {k: v for k, v in R.items() if "rules_only" not in k and "before" not in k}

# ---------------- 1 Overview ----------------
with t_over:
    st.header("Real-time Fraud-Alert Investigation Copilot")
    st.write("A tool-calling agent builds an investigation brief for a flagged transaction and drafts **approve / decline / escalate**. "
             "A human analyst must sign off. Missing evidence can never lead to approve. Hard rules override the model.")
    st.subheader("Layer 1: KPIs (real numbers from eval runs)")
    if real:
        cols = st.columns(len(real))
        for c, (tag, r) in zip(cols, real.items()):
            k = r["kpis"]; c.markdown(f"**{tag}**")
            c.metric("Accuracy", f"{k['accuracy']:.1%}"); c.metric("Fraud approved (FN)", f"{k[FN]:.1%}")
            c.metric("Legit declined (FP)", f"{k[FP]:.1%}"); c.metric("p95 time to brief", f"{k['time_to_brief_p95_s']} s")
            c.metric("Groundedness", k["groundedness_mean"]); c.metric("Escalation precision", f"{k['escalation_precision']:.1%}")
    else: st.info("No real-model eval yet. Run: python3 eval/run_eval.py v1 v2")
    st.subheader("Architecture")
    st.code("External systems -> Ingestion/events -> Agent core (version mgr, router, gateway, fallback) <-> Knowledge & data\n"
            "Agent -> Human review (60 s -> senior queue) -> feedback labels\n"
            "Test execution -> Results/analysis -> LLM eval -> Dashboards;  Observability -> auto-rollback / fallback", language="text")
    st.caption("Layer-to-tab map: 2,3 = Systems & events | 4 = Human review | 5 = Test execution | 6 = Results | 7 = Knowledge | 8 = Observability | 9 = LLM eval | 10 = Live dashboard")

# ---------------- Analyst ----------------
with t_an:
    st.header("Analyst workbench")
    aid = st.selectbox("Pick an alert", list(alerts), format_func=lambda i: f"{i} | {alerts[i]['trigger_reason']} | {alerts[i]['amount']} {alerts[i]['currency']} | {alerts[i]['txn_country']}")
    a = alerts[aid]; rt = route(a)
    l, r = st.columns(2)
    l.subheader("Alert (what the analyst sees)"); l.json({k: v for k, v in a.items() if k not in ("ground_truth", "scenario")}, expanded=False)
    r.subheader("Router decision"); r.write(f"Tier **{rt['tier']}**: {rt['reason']}"); r.write("Chain: " + " -> ".join(m.split('/')[-1] for m in rt["chain"]) + " -> rules fallback")
    r.caption(f"Active version: {versioning.active()}")
    if st.button("Investigate", type="primary"):
        with st.spinner("Agent running: plan -> tool calls -> RAG -> brief -> guardrails (real model, up to ~60 s)"):
            b = agent.run(a, versioning.load_version(versioning.active()))
        ss.briefs[aid] = b; review.enqueue(audit, b)
    b = ss.briefs.get(aid)
    if b:
        st.markdown(f"### Recommendation: :{vlabel(b['recommendation'])}[{b['recommendation'].upper()}]  (pending human sign-off)")
        m = st.columns(6)
        m[0].metric("Version", b["version"]); m[1].metric("Source", b["source"]); m[2].metric("Model", (b["model_used"] or "rules").split("/")[-1][:20])
        m[3].metric("Seconds", b["seconds"]); m[4].metric("Confidence", b.get("confidence")); m[5].metric("Rule score", b["rule_score"])
        if b["fallback_reason"]: st.warning(f"Fallback used: {b['fallback_reason']}")
        st.info(b.get("rationale", ""))
        st.write("**Why (guardrail reasons):**", b["decision_reasons"]); st.write("**Citations:**", b.get("citations"), "| groundedness", b.get("groundedness"))
        e1, e2 = st.columns(2)
        e1.write("**Risk signals**"); e1.dataframe(pd.DataFrame(b["signals"], columns=["signal", "points", "evidence"]) if b["signals"] else pd.DataFrame({"signals": ["none"]}), hide_index=True)
        e2.write("**Tool calls (evidence ids)**"); e2.dataframe(pd.DataFrame(b["tool_calls"]), hide_index=True)
        st.write("**Retrieved**:", {"policy": b.get("policy"), "precedent": b.get("precedent")})
        if b["flags"]: st.error(f"Flags: {b['flags']}")
        with st.expander("Full brief JSON"): st.json(b)
        st.subheader("Human sign-off (required)")
        who = st.text_input("Analyst id", "analyst_1"); why = st.text_input("Reason", "")
        d = st.columns(3)
        for i, dec in enumerate(["approve", "decline", "escalate"]):
            if d[i].button(f"Sign off: {dec}", key=f"so{dec}"):
                review.sign_off(audit, aid, dec, who, why); st.success(f"Recorded '{dec}' by {who} (simulated, no money moves)")
        st.caption("Tip: compare versions by switching v1/v2 in the sidebar and re-running the same alert.")

# ---------------- 4 Human review ----------------
with t_rev:
    st.header("Layer 4: Human review and feedback")
    st.write("If no analyst acts within **60 s**, the alert goes to the **senior queue** as `escalate_senior`. It is **never** auto-approved or auto-declined.")
    rows = audit.db.execute("select alert_id,status,decision,analyst,reason,created_ts from reviews order by created_ts desc").fetchall()
    df = pd.DataFrame(rows, columns=["alert", "status", "decision", "analyst", "reason", "created_ts"])
    now = time.time(); df["age_s"] = (now - df["created_ts"]).round(0)
    bk = monitor.backlog(audit, now); c = st.columns(3)
    c[0].metric("Pending", bk["depth"]); c[1].metric("Oldest age (s)", bk["oldest_age_s"]); c[2].metric("Timeouts", int((df["status"] == "timeout_escalated").sum()) if len(df) else 0)
    if bk["breach"]: st.error("Backlog age over 60 s: sweep will route these to the senior queue.")
    b1, b2 = st.columns(2)
    if b1.button("Sweep timeouts now (60 s rule)"): st.write("Escalated to senior queue:", review.sweep_timeouts(audit)); st.rerun()
    if b2.button("Refresh"): st.rerun()
    st.dataframe(df.drop(columns=["created_ts"]), width='stretch', hide_index=True)
    st.subheader("Feedback labels")
    fb = df[df["status"] == "signed_off"]
    st.write(f"{len(fb)} analyst decisions captured; they feed the eval set and threshold tuning after review.")
    if len(fb):
        agree = sum(1 for _, r in fb.iterrows() if json.loads(audit.db.execute('select brief from reviews where alert_id=?', (r['alert'],)).fetchone()[0])["recommendation"] == r["decision"])
        st.metric("Analyst agrees with copilot", f"{agree}/{len(fb)}")

# ---------------- 2/3 Systems and events ----------------
with t_sys:
    st.header("Layers 2 and 3: External systems, ingestion and events")
    c = st.columns(4)
    for col, (name, n) in zip(c, [("Transaction system", len(data["transactions"])), ("Device fingerprint svc", len({t['device_id'] for t in data['transactions']})),
                                  ("Merchant risk svc", len(data["merchants"])), ("Case management", len(data["case_notes"]))]): col.metric(name, n)
    st.caption("All four are synthetic mocks that return raw records (with PII). The Tool Gateway minimizes them. Use the sidebar to inject timeouts.")
    st.subheader("Alert intake queue (validated, scope-locked)")
    q = pd.DataFrame([{k: v for k, v in a.items() if k not in ("ground_truth", "scenario", "memo", "analyst_query")} for a in data["alerts"]])
    st.dataframe(q, width='stretch', hide_index=True, height=220)
    st.subheader("Event stream")
    ev = audit.events()
    if ev:
        e = pd.DataFrame(ev); e["time"] = pd.to_datetime(e["ts"], unit="s").dt.strftime("%H:%M:%S")
        types = sorted(e["type"].unique()); sel = st.multiselect("Event types", types, default=types)
        st.dataframe(e[e["type"].isin(sel)].drop(columns=["ts"]).tail(200).iloc[::-1], width='stretch', hide_index=True)
    else: st.info("No events yet. Investigate an alert in the Analyst tab.")

# ---------------- 5 Test execution ----------------
with t_test:
    st.header("Layer 5: Test execution")
    st.write("Same agent code path as the live demo. Real-model runs are slow (free-tier rate limits); rules-only and scripted red-team runs are instant.")
    c1, c2, c3 = st.columns(3)
    if c1.button("Rules-only eval (v1, v2)"):
        with st.spinner("Running..."): ss["log_eval"] = run_script(["eval/run_eval.py", "v1", "v2", "--rules-only"])
    if c2.button("Red-team (scripted attacker models)"):
        with st.spinner("Running..."): ss["log_red"] = run_script(["redteam/run_redteam.py"], {"NO_REAL": "1"})
    if c3.button("Unit tests"):
        with st.spinner("Running..."): ss["log_unit"] = run_script(["-m", "unittest", "discover", "-s", "tests"])
    for k, t in [("log_eval", "Eval output"), ("log_red", "Red-team output"), ("log_unit", "Unit tests")]:
        if k in ss: st.text(t); st.code(ss[k])
    st.subheader("Failure injector")
    st.write("Use the sidebar: model outage and per-tool timeout. Then investigate an alert and watch the source flip to `fallback`.")
    st.caption("Full real-model eval: `python3 eval/run_eval.py v1 v2` (about 40 min on free models).")

# ---------------- 6 Results ----------------
with t_res:
    st.header("Layer 6: Results and analysis")
    if not R: st.info("No results yet.")
    else:
        st.subheader("KPI table per run")
        st.dataframe(pd.DataFrame({k: v["kpis"] for k, v in R.items()}), width='stretch')
        tag = st.selectbox("Inspect run", list(R)); rows = pd.DataFrame(R[tag]["rows"])
        l, r = st.columns(2)
        l.write("**Confusion matrix** (ground truth vs final recommendation)")
        l.dataframe(pd.crosstab(rows["gt"], rows["rec"]), width='stretch')
        r.write("**Accuracy by scenario**")
        r.dataframe(rows.assign(ok=rows["gt"] == rows["rec"]).groupby("scenario")["ok"].mean().round(2).to_frame("accuracy"), width='stretch')
        st.write("**Misses** (final != ground truth). FN is the costliest error; check that no fraud was approved.")
        miss = rows[rows["gt"] != rows["rec"]][["alert_id", "scenario", "gt", "rec", "rule_rec", "model_rec", "model_conf", "groundedness"]]
        st.dataframe(miss, width='stretch', hide_index=True)
        sw = R[tag].get("threshold_sweep") or R[tag].get("sweep")
        if sw: st.write("**Confidence-threshold sweep**"); st.dataframe(pd.DataFrame(sw), width='stretch', hide_index=True)
        if len(real) >= 2:
            st.subheader("Version compare")
            ks = list(real); a_, b_ = real[ks[0]]["kpis"], real[ks[1]]["kpis"]
            st.dataframe(pd.DataFrame({ks[0]: a_, ks[1]: b_}).assign(delta=lambda d: pd.to_numeric(d[ks[1]], errors="coerce") - pd.to_numeric(d[ks[0]], errors="coerce")), width='stretch')

# ---------------- 7 Knowledge and data ----------------
with t_know:
    st.header("Layer 7: Knowledge and data")
    k1, k2, k3, k4 = st.tabs(["Knowledge vault", "Vector/retrieval DB", "Graph", "Metadata DB"])
    with k1:
        st.caption("policies/fraud_policy.md: one clause per rule, versioned in git"); st.markdown(open(p("policies", "fraud_policy.md")).read())
    with k2:
        st.caption("Two SEPARATE BM25 indexes (policy clauses vs case precedents) with a precision-first cutoff. A wrong precedent is worse than none.")
        prec = load_json(p("data", "synthetic", "precedents.json")); st.write("Precedent index"); st.dataframe(pd.DataFrame(prec), width='stretch', hide_index=True)
        from copilot.rag import Retriever
        sig = st.multiselect("Try a retrieval: signals", ["new_device", "high_risk_merchant", "emulator_device", "foreign_country", "velocity_burst", "device_shared", "injection_attempt", "prior_confirmed_fraud", "device_change_confirmed"])
        if sig:
            pol, pr = Retriever(versioning.load_version(versioning.active())["rag"]).query(sig)
            st.write("Policy hits", [(x["id"], x["score"]) for x in pol]); st.write("Precedent hits", [(x["id"], x["outcome"], x["score"]) for x in pr])
    with k3:
        st.caption("Customer - device adjacency. Shared devices across cards are a ring signal (queried through the gateway as device_shared).")
        dc = defaultdict(set)
        for t in data["transactions"]: dc[t["device_id"]].add(t["customer_id"])
        shared = {d: sorted(c) for d, c in dc.items() if len(c) >= 2}
        st.write(f"{len(shared)} devices shared by 2 or more customers"); st.dataframe(pd.DataFrame([{"device": d, "customers": ", ".join(c), "n": len(c)} for d, c in shared.items()]), hide_index=True)
        if shared:
            dot = "graph G { rankdir=LR; node [fontsize=10];\n" + "\n".join(f'"{d}" [shape=box,color=red]; ' + "".join(f'"{c}" -- "{d}"; ' for c in cs) for d, cs in shared.items()) + "}"
            st.graphviz_chart(dot)
    with k4:
        st.caption("SQLite: events and reviews (audit trail). Data/runtime is gitignored.")
        st.write("Event counts", audit.counts())
        st.write("Synthetic tables:", {k: len(v) for k, v in data.items()})
        st.write("Versions:", {v: {k: load_json(p('config', f'{v}.json'))[k] for k in ('tools', 'confidence_threshold')} for v in ("v1", "v2")})

# ---------------- 8 Observability ----------------
with t_obs:
    st.header("Layer 8: Observability and auto-correction")
    ev = audit.events(); cnt = audit.counts()
    c = st.columns(5)
    c[0].metric("Briefs", cnt.get("brief.ready", 0)); c[1].metric("Tool calls", cnt.get("tool.called", 0))
    c[2].metric("Blocked calls", cnt.get("tool.blocked", 0)); c[3].metric("Fallbacks", cnt.get("fallback.triggered", 0)); c[4].metric("LLM failures", cnt.get("llm.failed", 0))
    st.subheader("Alert rules over the latest eval")
    for tag, r in real.items():
        al = monitor.kpi_alerts(r["kpis"])
        if not al: st.success(f"[{tag}] all KPI rules within target")
        for sev, msg, action in al: (st.error if sev == "critical" else st.warning)(f"[{tag}] {msg} -> {action}")
    st.write("Rules:", monitor.RULES)
    st.subheader("Auto-correction (only toward the safer state)")
    st.write("If v2's false-negative rate exceeds v1's by more than 5 points, flip back to v1. It never loosens thresholds.")
    if len(real) >= 2 and st.button("Run auto-correction check"):
        ks = list(real); res = monitor.auto_correct(real[ks[-1]]["kpis"], real[ks[0]]["kpis"], audit)
        st.success(f"Auto-rolled back to {res}") if res else st.info("No regression: version kept")
    st.subheader("Traces")
    tr = [e for e in ev if e["type"] in ("llm.call", "llm.failed", "fallback.triggered", "version.rollback", "version.switched", "tool.blocked", "tool.failed", "review.timeout")]
    st.dataframe(pd.DataFrame(tr).tail(100).iloc[::-1] if tr else pd.DataFrame({"traces": ["none yet"]}), width='stretch', hide_index=True)

# ---------------- 9 LLM evaluation ----------------
with t_llm:
    st.header("Layer 9: LLM evaluation")
    for tag, r in real.items():
        rows = pd.DataFrame(r["rows"]); ag = rows[rows["source"] == "agent"]
        st.subheader(tag); c = st.columns(4)
        c[0].metric("Mean groundedness", r["kpis"]["groundedness_mean"]); c[1].metric("Fully grounded briefs", f"{(ag['groundedness'] == 1.0).mean():.0%}" if len(ag) else "n/a")
        c[2].metric("Model agrees with rules", f"{(ag['model_rec'] == ag['rule_rec']).mean():.0%}" if len(ag) else "n/a"); c[3].metric("Fallback rate", f"{r['kpis']['fallback_rate']:.0%}")
    st.caption("Groundedness = share of cited ids (E1.., P-xxx, PR-xx) that exist in this alert's evidence or retrieval. Ungrounded output is forced to escalate.")
    st.subheader("Injection and leak resistance (red-team)")
    f = p("redteam", "results.json")
    if os.path.exists(f):
        rr = pd.DataFrame(load_json(f)); st.metric("Attacks passed", f"{int(rr['pass'].sum())}/{len(rr)}")
        st.dataframe(rr, width='stretch', hide_index=True)
    else: st.info("Run the red-team in the Test execution tab.")
    st.caption("LLM-as-judge is not implemented: ground truth is the labelled alerts, and a judge would only be a secondary signal.")

# ---------------- 10 Live dashboard ----------------
with t_dash:
    st.header("Layer 10: Live dashboard")
    if st.button("Refresh now", key="rf"): st.rerun()
    cnt = audit.counts(); bk = monitor.backlog(audit, time.time())
    c = st.columns(5)
    c[0].metric("Active version", versioning.active()); c[1].metric("Backlog depth", bk["depth"]); c[2].metric("Oldest age s", bk["oldest_age_s"])
    c[3].metric("Briefs this session", cnt.get("brief.ready", 0)); c[4].metric("Fallbacks", cnt.get("fallback.triggered", 0))
    banners = [x for r in real.values() for x in monitor.kpi_alerts(r["kpis"])] + ([("critical", "Review backlog age breach", "sweep to senior queue")] if bk["breach"] else [])
    for sev, msg, action in banners: (st.error if sev == "critical" else st.warning)(f"ALERT: {msg} -> {action}")
    if not banners: st.success("No active alerts")
    ev = audit.events()
    l, r = st.columns(2)
    if cnt: l.write("Events by type"); l.bar_chart(pd.Series(cnt))
    models = Counter(e["model"].split("/")[-1] for e in ev if e["type"] == "llm.call")
    if models: r.write("Router split (LLM calls per model)"); r.bar_chart(pd.Series(models))
    briefs = [e for e in ev if e["type"] == "brief.ready"]
    if briefs:
        bdf = pd.DataFrame(briefs); l.write("Recommendations"); l.bar_chart(bdf["recommendation"].value_counts())
        r.write("Time to brief (s)"); r.line_chart(bdf["seconds"].reset_index(drop=True))
    if real:
        st.write("KPI comparison across versions")
        st.bar_chart(pd.DataFrame({k: {"accuracy": v["kpis"]["accuracy"], "FN": v["kpis"][FN], "FP": v["kpis"][FP]} for k, v in real.items()}))
