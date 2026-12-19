"""Layers 6 and 9: results, analysis, LLM evaluation."""
import os, streamlit as st, pandas as pd
from copilot.config import p, load_json
from ui import shared
R, real = shared.results()
st.title("Evaluation")
if not R: st.info("No results yet. Run `python3 eval/run_eval.py v1 v2`."); st.stop()
t1, t2, t3, t4 = st.tabs(["KPIs and compare", "Error analysis", "Threshold sweep", "LLM evaluation"])
with t1:
    st.dataframe(pd.DataFrame({k: v["kpis"] for k, v in R.items()}), width="stretch")
    st.caption("`*_rules_only` = no model (the fallback path). `v1_before_prompt_fix` = earlier prompt that left the labels undefined. Time saved assumes 10 min manual vs 3 min assisted per alert.")
    if len(real) >= 2:
        ks = list(real); a, b = real[ks[0]]["kpis"], real[ks[1]]["kpis"]
        st.subheader(f"{ks[0].upper()} vs {ks[1].upper()}")
        c = st.columns(4)
        for col, (name, key, good_up) in zip(c, [("Accuracy", "accuracy", True), ("Fraud approved", shared.FN, False), ("Fraud not declined", "fraud_not_declined_rate", False), ("Escalation precision", "escalation_precision", True)]):
            col.metric(name, f"{b[key]:.1%}", f"{(b[key] - a[key]) * 100:+.1f} pts", delta_color="normal" if good_up else "inverse", border=True)
        st.bar_chart(pd.DataFrame({k: {"accuracy": v["kpis"]["accuracy"], "escalation precision": v["kpis"]["escalation_precision"], "fraud approved (FN)": v["kpis"][shared.FN]} for k, v in real.items()}), stack=False)
with t2:
    tag = st.segmented_control("Run", list(R), default=list(real)[-1] if real else list(R)[0])
    rows = pd.DataFrame(R[tag]["rows"]); l, r = st.columns(2)
    with l, st.container(border=True):
        st.markdown("**Confusion matrix** (ground truth × final recommendation)"); st.dataframe(pd.crosstab(rows["gt"], rows["rec"]), width="stretch")
    with r, st.container(border=True):
        st.markdown("**Accuracy by scenario**"); st.dataframe(rows.assign(ok=rows["gt"] == rows["rec"]).groupby("scenario")["ok"].mean().round(2).to_frame("accuracy"), width="stretch")
    miss = rows[rows["gt"] != rows["rec"]]
    st.markdown(f"**Misses ({len(miss)})**. A fraud that was approved would be the worst case: **{int(((miss['gt'] == 'decline') & (miss['rec'] == 'approve')).sum())}** here.")
    st.dataframe(miss[["alert_id", "scenario", "gt", "rec", "rule_rec", "model_rec", "model_conf", "groundedness"]], hide_index=True, width="stretch")
with t3:
    tag = st.selectbox("Run", [k for k, v in R.items() if v.get("threshold_sweep")] or [None])
    if tag:
        sw = pd.DataFrame(R[tag]["threshold_sweep"]).set_index("threshold"); st.line_chart(sw[["accuracy", "FN", "FP", "esc_precision"]]); st.dataframe(sw, width="stretch")
        st.caption("Post-hoc recompute on recorded model outputs. It ignores the grounding guardrail, so it reads a little higher than the live number. Accuracy plateaus at 0.5–0.7 with FN 0 throughout.")
with t4:
    for tag, r in real.items():
        rows = pd.DataFrame(r["rows"]); ag = rows[rows["source"] == "agent"]
        st.markdown(f"**{tag.upper()}**"); c = st.columns(4)
        c[0].metric("Mean groundedness", r["kpis"]["groundedness_mean"], border=True)
        c[1].metric("Fully grounded briefs", f"{(ag['groundedness'] == 1.0).mean():.0%}", border=True)
        c[2].metric("Model agrees with rules", f"{(ag['model_rec'] == ag['rule_rec']).mean():.0%}", border=True)
        c[3].metric("Fallback rate", f"{r['kpis']['fallback_rate']:.0%}", border=True)
    st.caption("Groundedness = share of cited ids (E1.., P-xxx, PR-xx) that exist in this alert's evidence or retrieval. Ungrounded output is forced to escalate. No LLM-as-judge: ground truth is the labelled alerts.")
    f = p("redteam", "results.json")
    if os.path.exists(f):
        rr = pd.DataFrame(load_json(f)); st.metric("Red-team: injection and leak checks passed", f"{int(rr['pass'].sum())}/{len(rr)}", border=True)
