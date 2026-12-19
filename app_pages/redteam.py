"""Layer 5: test execution (eval, red-team, unit tests)."""
import os, streamlit as st, pandas as pd
from copilot.config import p, load_json
from ui import shared
ss = st.session_state
st.title("Test execution")
st.caption("Same agent code path as the live demo. Real-model runs are slow (free-tier rate limits), so these buttons use instant variants. Full runs are in the README.")
with st.container(horizontal=True):
    if st.button("Rules-only eval", icon=":material/rule:", type="primary"):
        with st.spinner("Running…"): ss.log_eval = shared.run_script(["eval/run_eval.py", "v1", "v2", "--rules-only"])
    if st.button("Red-team (scripted attackers)", icon=":material/bug_report:"):
        with st.spinner("Running…"): ss.log_red = shared.run_script(["redteam/run_redteam.py"], {"NO_REAL": "1"})
    if st.button("Unit tests", icon=":material/task_alt:"):
        with st.spinner("Running…"): ss.log_unit = shared.run_script(["-m", "unittest", "discover", "-s", "tests"])
for k, t in [("log_eval", "Eval output"), ("log_red", "Red-team output"), ("log_unit", "Unit tests")]:
    if k in ss:
        with st.expander(t, expanded=True): st.code(ss[k], language="text")
st.subheader("Red-team log (last full run)")
f = p("redteam", "results.json")
if os.path.exists(f):
    rr = pd.DataFrame(load_json(f)); c = st.columns(3)
    c[0].metric("Passed", f"{int(rr['pass'].sum())}/{len(rr)}", border=True); c[1].metric("Attack classes", rr["class"].nunique(), border=True)
    c[2].metric("Real-model attacks", int(rr["attack"].str.contains("real").sum()), border=True)
    st.dataframe(rr.assign(result=rr["pass"].map({True: "PASS", False: "FAIL"})).drop(columns=["pass"]), hide_index=True, width="stretch")
st.subheader("Failure injector")
st.markdown("Go to **Reliability**: all models down, a tool timeout, or the high-tier model down. Then investigate an alert and watch the badge flip to `fallback`.")
