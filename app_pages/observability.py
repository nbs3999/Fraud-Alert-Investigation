"""Layers 8 and 10: observability, alert rules, live metrics."""
import time, streamlit as st, pandas as pd
from collections import Counter
from copilot import monitor
from ui import shared
S = shared.S(); A = S["audit"]; R, real = shared.results()
st.title("Observability")
if st.button("Refresh", icon=":material/refresh:"): st.rerun()
cnt = A.counts(); bk = monitor.backlog(A, time.time())
c = st.columns(6)
for col, (n, v) in zip(c, [("Briefs", cnt.get("brief.ready", 0)), ("Tool calls", cnt.get("tool.called", 0)), ("Blocked calls", cnt.get("tool.blocked", 0)),
                           ("Fallbacks", cnt.get("fallback.triggered", 0)), ("Model failures", cnt.get("llm.failed", 0)), ("Review backlog", bk["depth"])]): col.metric(n, v, border=True)
st.subheader("Alert rules")
banners = [(t, x) for t, r in real.items() for x in monitor.kpi_alerts(r["kpis"])] + ([("queue", ("critical", "Review backlog older than 60 s", "sweep to senior queue"))] if bk["breach"] else [])
for tag, (sev, msg, act) in banners:
    show = st.error if sev == "critical" else st.warning
    show(f"[{tag}] {msg} → {act}", icon=":material/notification_important:")
if not banners: st.success("All rules within target.", icon=":material/check_circle:")
st.caption(f"Rules: {monitor.RULES}")
ev = A.events(); l, r = st.columns(2)
with l, st.container(border=True):
    st.markdown("**Events by type**")
    if cnt: st.bar_chart(pd.Series(cnt))
    else: st.caption("No events yet.")
with r, st.container(border=True):
    models = Counter(e["model"].split("/")[-1] for e in ev if e["type"] == "llm.call"); st.markdown("**Router split (model calls)**")
    if models: st.bar_chart(pd.Series(models))
    else: st.caption("No model calls yet.")
briefs = pd.DataFrame([e for e in ev if e["type"] == "brief.ready"])
if len(briefs):
    l, r = st.columns(2)
    with l, st.container(border=True): st.markdown("**Recommendations**"); st.bar_chart(briefs["recommendation"].value_counts())
    with r, st.container(border=True): st.markdown("**Time to brief (s)**"); st.line_chart(briefs["seconds"].reset_index(drop=True))
st.subheader("Traces")
tr = [e for e in ev if e["type"] in ("llm.call", "llm.failed", "fallback.triggered", "version.rollback", "version.switched", "tool.blocked", "tool.failed", "review.timeout")]
st.dataframe(pd.DataFrame(tr).tail(100).iloc[::-1] if tr else pd.DataFrame({"traces": ["none yet"]}), hide_index=True, width="stretch")
