"""Shared state, helpers and sidebar for every page."""
import os, sys, subprocess, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
import streamlit as st
from copilot.config import p, load_json
from copilot.audit import Audit
from copilot.systems import Systems
from copilot.agent import Agent
from copilot.llm import LLMClient
from copilot import versioning, monitor

TOOLS = ["get_transactions", "get_device_fingerprint", "get_merchant_risk", "get_prior_case_notes", "get_velocity_features"]
FN, FP = "false_negative_rate (fraud approved)", "false_positive_rate (legit declined)"
REC_COLOR = {"approve": "green", "decline": "red", "escalate": "orange"}
REC_ICON = {"approve": ":material/check_circle:", "decline": ":material/block:", "escalate": ":material/escalator_warning:"}
VER_COLOR = {"v1": "blue", "v2": "orange"}
# One ready-made alert per behaviour, so a demo never needs the ground-truth labels.
SAMPLES = {"Routine purchase": "A001", "Clear fraud (crypto, new device)": "A020", "Subtle fraud (velocity)": "A030",
           "Ambiguous (travel)": "A037", "Known-device fraud": "A043"}

@st.cache_resource
def boot():
    data = {k: load_json(p("data", "synthetic", f"{k}.json")) for k in ["merchants", "customers", "transactions", "case_notes", "alerts"]}
    audit = Audit(p("data", "runtime", "audit.sqlite")); systems = Systems(data); llm = LLMClient()
    return {"data": data, "audit": audit, "systems": systems, "llm": llm, "agent": Agent(systems, audit, llm)}

def S():
    # If the audit DB file was deleted or replaced under a running server, reopen it instead of writing to an orphaned file.
    b = boot(); path = p("data", "runtime", "audit.sqlite")
    if not os.path.exists(path): boot.clear(); b = boot()
    return b
def alerts(): return {a["alert_id"]: a for a in S()["data"]["alerts"]}

def init_state():
    ss = st.session_state
    ss.setdefault("cases", {}); ss.setdefault("fail_models", False); ss.setdefault("fail_tool", "none")

def apply_failures():
    s, ss = S(), st.session_state
    s["llm"].down = {"*"} if ss.fail_models else ({load_json(p("config", "router.json"))["high_model"]} if ss.get("primary_down") else set())
    s["systems"].failures.clear()
    if ss.fail_tool != "none": s["systems"].failures[ss.fail_tool] = "timeout"

def results():
    R = monitor.load_results()
    real = {k: v for k, v in R.items() if "rules_only" not in k and "before" not in k}
    return R, real

def sidebar():
    ss = st.session_state
    with st.sidebar:
        st.markdown("### :material/shield: Fraud Copilot")
        st.caption("Drafts only. A human signs off. No money moves. Synthetic data.")
        with st.container(border=True):
            ver = versioning.active()
            st.caption("Active version"); st.markdown(f"## {ver.upper()}")
            c1, c2 = st.columns(2)
            if c1.button("v1", width="stretch", disabled=ver == "v1"): versioning.set_active("v1", S()["audit"], "sidebar"); st.rerun()
            if c2.button("v2", width="stretch", disabled=ver == "v2"): versioning.set_active("v2", S()["audit"], "sidebar"); st.rerun()
        if ss.fail_models or ss.get("primary_down") or ss.fail_tool != "none":
            st.warning("Failure injection ON" + (" · models down" if ss.fail_models else "") + (" · high-tier model down" if ss.get("primary_down") else "") + (f" · {ss.fail_tool} timing out" if ss.fail_tool != "none" else ""), icon=":material/bolt:")
            if st.button("Clear failures", icon=":material/check_circle:", width="stretch"):
                ss.fail_models, ss.fail_tool = False, "none"; ss.pop("primary_down", None); st.rerun()
        st.caption("Models (OpenRouter free tier): low = nemotron-nano, high = nemotron-ultra, then rules fallback.")

def run_script(args, env=None):
    r = subprocess.run([sys.executable] + args, cwd=ROOT, capture_output=True, text=True, env=dict(os.environ, **(env or {})), timeout=900)
    return (r.stdout + r.stderr)[-4000:]

def last_run_events(aid):
    ev = S()["audit"].events(aid); idx = max((i for i, e in enumerate(ev) if e["type"] == "alert.received"), default=0)
    return ev[idx:]

TITLES = {"alert.received": "Intake and scope lock", "router.decision": "Model router", "llm.call": "Model call", "llm.failed": "Model failed",
          "tool.called": "Tool call", "tool.blocked": "Tool call BLOCKED by gateway", "tool.failed": "Tool failed",
          "fallback.triggered": "Rules fallback", "brief.ready": "Brief ready", "review.requested": "Queued for human review"}
def timeline(events):
    for e in events:
        bad = e["type"] in ("tool.blocked", "tool.failed", "llm.failed", "fallback.triggered")
        detail = {k: v for k, v in e.items() if k not in ("ts", "alert_id", "type")}
        with st.status(TITLES.get(e["type"], e["type"]) + (f" · {e['tool']}" if e.get("tool") else ""), type="step", state="error" if bad else "complete"):
            st.caption(", ".join(f"{k}={str(v)[:70]}" for k, v in detail.items()) or "ok")

def badges(items):
    with st.container(horizontal=True):
        for label, icon, color in items: st.badge(label, icon=icon, color=color)
