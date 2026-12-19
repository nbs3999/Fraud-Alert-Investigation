"""Versions + live rollback, fallback simulation, model router, auto-correction."""
import streamlit as st, pandas as pd
from copilot import versioning, monitor
from copilot.router import route
from copilot.config import p, load_json
from ui import shared
S, ss, AL = shared.S(), st.session_state, shared.alerts()
st.title("Reliability")

st.subheader("Versions and live rollback")
c = st.columns([1, 1, 1, 1, 3], vertical_alignment="bottom")
c[0].metric("Active", versioning.active().upper(), border=True)
if c[1].button("Promote v2", icon=":material/arrow_upward:", width="stretch"): versioning.set_active("v2", S["audit"], "reliability page"); st.rerun()
if c[2].button("Roll back", icon=":material/undo:", width="stretch"):
    try: versioning.rollback(S["audit"], "reliability page"); st.rerun()
    except RuntimeError as e: st.error(str(e))
c[4].caption("History: " + " → ".join(h.upper() for h in load_json(p("config", "active_version.json"))["history"]))
v1, v2 = versioning.load_version("v1"), versioning.load_version("v2")
st.dataframe(pd.DataFrame({"v1": {"tools": ", ".join(v1["tools"]), "approve ≤": v1["approve_score"], "decline ≥": v1["decline_score"], "confidence threshold": v1["confidence_threshold"]},
                           "v2": {"tools": ", ".join(v2["tools"]), "approve ≤": v2["approve_score"], "decline ≥": v2["decline_score"], "confidence threshold": v2["confidence_threshold"]}}), width="stretch")
with st.container(border=True):
    st.markdown("**Live rollback demo**: run an alert on v2, flip the pointer back to v1 (logged), run the same alert again.")
    aid = st.selectbox("Alert", list(shared.SAMPLES.values()), index=2, format_func=lambda i: f"{i} · " + next(k for k, v in shared.SAMPLES.items() if v == i))
    if st.button("Run v2 → rollback → v1", type="primary", icon=":material/play_arrow:"):
        out = []
        with st.status("Running both versions…", type="compact") as stt:
            versioning.set_active("v2", S["audit"], "demo start"); out.append(S["agent"].run(AL[aid], versioning.load_version("v2")))
            versioning.rollback(S["audit"], "live rollback demo"); out.append(S["agent"].run(AL[aid], versioning.load_version(versioning.active())))
            versioning.set_active("v2", S["audit"], "demo restore"); stt.update(label="Done", state="complete")
        ss.rb = out
    if "rb" in ss:
        cols = st.columns(2)
        for col, b, t in zip(cols, ss.rb, ("Before rollback", "After rollback")):
            with col, st.container(border=True):
                st.caption(t); st.markdown(f"### {b['version'].upper()} → :{shared.REC_COLOR[b['recommendation']]}[{b['recommendation'].upper()}]")
                st.caption(f"rule score {b['rule_score']} · tools: {len(b['tool_calls'])} · source {b['source']} · {b['seconds']} s")
                r_ = b.get("rationale", ""); st.write(r_ if len(r_) <= 420 else r_[:420].rsplit(" ", 1)[0] + "…")

st.divider(); st.subheader("Fallback: simulate failures")
st.caption("Every brief marks its source. On any model or tool failure the deterministic rules triage answers instead; missing evidence never approves.")
c = st.columns(4)
if c[0].button("All models down", icon=":material/cloud_off:", width="stretch"): ss.fail_models = True; st.rerun()
tool = c[1].selectbox("Tool to time out", ["none"] + shared.TOOLS, index=(["none"] + shared.TOOLS).index(ss.fail_tool), label_visibility="collapsed")
if tool != ss.fail_tool: ss.fail_tool = tool; st.rerun()
if c[2].button("High-tier model down (failover)", icon=":material/swap_horiz:", width="stretch"): ss.fail_models = False; ss.primary_down = True; st.rerun()
if c[3].button("Clear failures", icon=":material/check_circle:", width="stretch"): ss.fail_models, ss.fail_tool = False, "none"; ss.pop("primary_down", None); st.rerun()
st.info("Now go to **Investigate** and run an alert: the badge flips to `fallback` with the reason.", icon=":material/arrow_forward:")

st.divider(); st.subheader("Model router policy")
cfg = load_json(p("config", "router.json"))
st.markdown(f"- **HIGH** tier if trigger is in `{cfg['high_triggers']}` or amount ≥ **{cfg['high_amount']}**, else **LOW**.\n- LOW → `{cfg['low_model'].split('/')[-1]}` · HIGH → `{cfg['high_model'].split('/')[-1]}`.\n"
            "- Each tier fails over to the other model, then to the rules fallback.")
probe = st.selectbox("Probe an alert", list(AL), format_func=lambda i: f"{i} · {AL[i]['trigger_reason']} · {AL[i]['amount']}")
d = route(AL[probe]); st.info(f"**{d['tier'].upper()}** · {d['reason']} → " + " → ".join(m.split('/')[-1] for m in d["chain"]) + " → rules", icon=":material/alt_route:")

st.divider(); st.subheader("Auto-correction")
st.caption("Bounded: it only moves to a safer state (rollback, fallback, force-escalate). It never loosens thresholds.")
R, real = shared.results()
if len(real) >= 2:
    ks = list(real)
    if st.button("Check for regression (v2 vs v1)", icon=":material/policy:"):
        res = monitor.auto_correct(real[ks[-1]]["kpis"], real[ks[0]]["kpis"], S["audit"])
        if res: st.warning(f"Regression: auto-rolled back to {res}")
        else: st.success("No regression: the FN rate did not worsen. Version kept.")
