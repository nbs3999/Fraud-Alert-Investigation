"""Layer 4: human review queue, 60 s timeout, feedback labels."""
import time, json, streamlit as st, pandas as pd
from copilot import review, monitor
from ui import shared
A = shared.S()["audit"]
st.title("Human review")
st.caption("This page checks every 5 s and applies the rule automatically. If no analyst acts within 60 s the alert goes to the **senior queue** (`escalate_senior`). It is never auto-approved or auto-declined.")
@st.fragment(run_every="5s")
def queue():
    now = time.time()
    auto = review.sweep_timeouts(A, now)   # auto-proceed: anything pending >= 60 s goes to the senior queue
    if auto: st.toast(f"60 s timeout: {auto} escalated to the senior queue", icon=":material/timer:")
    bk = monitor.backlog(A, now)
    rows = A.db.execute("select alert_id,status,decision,analyst,reason,created_ts,brief from reviews order by created_ts desc").fetchall()
    df = pd.DataFrame(rows, columns=["alert", "status", "decision", "analyst", "reason", "created_ts", "brief"])
    c = st.columns(4)
    c[0].metric("Pending", bk["depth"], border=True); c[1].metric("Oldest age", f"{bk['oldest_age_s']} s", border=True)
    c[2].metric("Timed out to senior", int((df["status"] == "timeout_escalated").sum()) if len(df) else 0, border=True)
    c[3].metric("Signed off", int((df["status"] == "signed_off").sum()) if len(df) else 0, border=True)
    if bk["breach"]: st.error("A pending alert is older than 60 s. Sweeping will route it to the senior queue.", icon=":material/timer:")
    with st.container(horizontal=True):
        if st.button("Sweep timeouts now", icon=":material/timer:", type="primary"):
            out = review.sweep_timeouts(A); st.toast(f"Escalated to senior queue: {out or 'none'}"); st.rerun()
        if st.button("Refresh", icon=":material/refresh:"): st.rerun()
    if df.empty: st.info("Queue is empty. Investigate an alert first.", icon=":material/inbox:")
    else:
        df["copilot"] = [json.loads(b)["recommendation"] for b in df["brief"]]; df["age_s"] = (now - df["created_ts"]).round(0)
        st.dataframe(df[["alert", "status", "copilot", "decision", "analyst", "reason", "age_s"]], hide_index=True, width="stretch")
        fb = df[df["status"] == "signed_off"]
        st.subheader("Feedback labels")
        if len(fb):
            agree = int((fb["copilot"] == fb["decision"]).sum())
            st.metric("Analyst agrees with copilot", f"{agree}/{len(fb)}", border=True)
            st.caption("Overrides become labelled feedback for the eval set and threshold tuning. They enter the precedent index only after review, to avoid poisoning it.")
        else: st.caption("No sign-offs yet.")

queue()
