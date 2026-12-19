"""Layer 1 KPIs + architecture."""
import streamlit as st
from ui import shared
R, real = shared.results()
st.title("Fraud-Alert Investigation Copilot")
st.caption("A tool-calling agent builds an investigation brief and drafts approve / decline / escalate. A human analyst must sign off. "
           "Missing evidence can never lead to approve, and hard rules override the model.")
with st.container(border=True):
    st.markdown("### Start here: this is not a chatbot")
    st.markdown("It is an **alert-investigation workbench**. In real life a fraud system flags a transaction and an analyst opens it here. "
                "Here the 45 flagged alerts are synthetic and already queued.\n\n"
                "1. Open **Investigate**. The **alert inbox** lists flagged transactions. Click **Take next new alert** (or click a row, or use *Demo alerts*).\n"
                "2. The copilot builds the **brief** by itself in about 20 s: it calls the systems, scores risk, cites policy and precedent, and drafts approve / decline / escalate.\n"
                "3. Read it, then **sign off** with Approve / Decline / Escalate. Nothing is final until you do, and no money moves.\n"
                "4. Don't sign off? After 60 s the alert goes to the senior queue (see **Human review**).\n"
                "5. Try **Reliability** to break a model or tool and watch the fallback, or roll v2 back to v1.")
st.subheader("KPIs (real models, 45 labelled synthetic alerts)")
if not real: st.info("No real-model eval yet. Run `python3 eval/run_eval.py v1 v2`.")
for tag, r in real.items():
    k = r["kpis"]
    st.markdown(f"**{tag.upper()}**")
    c = st.columns(6)
    c[0].metric("Accuracy", f"{k['accuracy']:.1%}", border=True)
    c[1].metric("Fraud approved (FN)", f"{k[shared.FN]:.1%}", help="Costliest error. Target 0.", border=True)
    c[2].metric("Legit declined (FP)", f"{k[shared.FP]:.1%}", border=True)
    c[3].metric("Escalation precision", f"{k['escalation_precision']:.1%}", border=True)
    c[4].metric("p95 time to brief", f"{k['time_to_brief_p95_s']} s", help="Target under 60 s", border=True)
    c[5].metric("Groundedness", k["groundedness_mean"], border=True)
st.subheader("How it works")
l, r = st.columns(2)
with l, st.container(border=True):
    st.markdown("**Request flow**")
    st.markdown("1. Alert intake, scope lock (customer, card, alert)\n2. Version manager loads v1 / v2\n3. Router picks a model by risk tier and amount\n"
                "4. Agent plans, calls tools through the **gateway** (allow-lists, scope, PII minimization, audit)\n5. Rule engine scores signals; RAG fetches policy + precedent\n"
                "6. Brief writer drafts JSON; guardrails force **escalate** on low confidence or disagreement with rules\n7. **Human signs off** (60 s timeout goes to the senior queue)\n"
                "8. Any model or tool failure uses the **rules fallback**")
with r, st.container(border=True):
    st.markdown("**Where to look**")
    st.markdown("- **Investigate**: run an alert end to end\n- **Human review**: queue, 60 s timeout, feedback\n- **Reliability**: versions, rollback, failure injection, router\n"
                "- **Evaluation**: KPIs, confusion matrix, threshold sweep, LLM eval\n- **Test execution**: red-team and unit tests\n- **Knowledge & data**: policy, retrieval, graph, metadata DB\n"
                "- **Systems & events**: mock systems, event stream\n- **Observability**: alert rules, auto-correction, live metrics")
