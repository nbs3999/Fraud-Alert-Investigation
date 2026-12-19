"""Live demo of the mandatory scenarios. Usage: python demo.py [versions|rollback|fallback|router|review|all]
Prints what happens; every scene uses the real agent code path and real OpenRouter models (cached on repeat)."""
import sys, json, time
from copilot.config import p, load_json
from copilot.audit import Audit
from copilot.systems import Systems
from copilot.agent import Agent
from copilot import versioning, review
from copilot.router import route
from copilot.llm import LLMClient

DATA = {k: load_json(p("data", "synthetic", f"{k}.json")) for k in ["merchants", "customers", "transactions", "case_notes", "alerts"]}
AL = {a["scenario"]: a for a in reversed(DATA["alerts"])}
def show(b): print(f"  alert {b['alert_id']} v={b['version']} source={b['source']} model={b['model_used']} -> {b['recommendation'].upper()} (rule_score={b['rule_score']}, {b['seconds']}s)"
                   + (f"\n    fallback_reason: {b['fallback_reason']}" if b["fallback_reason"] else "") + f"\n    reasons: {b['decision_reasons']}")
def mk(llm=None): a = Audit(); s = Systems(DATA); return a, s, Agent(s, a, llm or LLMClient())

def scene_versions_rollback():
    print("\n== 1. VERSIONS + LIVE ROLLBACK ==")
    a, s, ag = mk(); alert = AL["fraud_subtle"]
    versioning.set_active("v2", a, "demo start"); print("active:", versioning.active(), "| alert scenario: fraud_subtle (ground truth: decline)")
    show(ag.run(alert, versioning.load_version(versioning.active())))
    print("-> operator rolls back v2 -> v1 (pointer flip, logged). Same alert, same models:"); prev = versioning.rollback(a, "demo: v2 regression")
    print("active:", versioning.active()); show(ag.run(alert, versioning.load_version(versioning.active())))
    print("(v1 has no velocity tool, so it misses the velocity/shared-device signals: rule score drops and the call changes from DECLINE to ESCALATE. Rolling back is safe but loses recall.)")
    versioning.set_active("v2", a, "restore")

def scene_fallback():
    print("\n== 2. FALLBACK ==")
    alert = AL["fraud_clear"]; cfg = versioning.load_version("v2")
    print("a) all models down:"); llm = LLMClient(); llm.down = {"*"}; a, s, ag = mk(llm); show(ag.run(alert, cfg))
    print("b) merchant-risk tool timing out:"); a, s, ag = mk(); s.failures["get_merchant_risk"] = "timeout"; show(ag.run(alert, cfg))
    print("   tool events:", [(e["type"], e.get("tool")) for e in a.events(alert["alert_id"]) if e["type"].startswith("tool.f") or e["type"] == "fallback.triggered"])
    print("c) primary model down only -> router fails over to the other model:")
    llm = LLMClient(); r = route(alert); llm.down = {r["chain"][0]}; a, s, ag = mk(llm); show(ag.run(alert, cfg))

def scene_router():
    print("\n== 3. MODEL ROUTER ==")
    cfg = versioning.load_version("v2")
    for sc in ("legit_routine", "fraud_clear"):
        alert = AL[sc]; r = route(alert); print(f"  {sc}: {r['reason']} -> chain {r['chain']}")
        a, s, ag = mk(); show(ag.run(alert, cfg))

def scene_review():
    print("\n== 4. HUMAN REVIEW + 60 s TIMEOUT ==")
    a, s, ag = mk(); cfg = versioning.load_version("v2")
    b1 = ag.run(AL["legit_routine"], cfg); b2 = ag.run(AL["ambiguous_travel"], cfg)
    t0 = time.time(); review.enqueue(a, b1, t0); review.enqueue(a, b2, t0)
    print("queue:", review.pending(a)); review.sign_off(a, b1["alert_id"], b1["recommendation"], "analyst_demo", "agree with brief", t0 + 20)
    print("analyst signed off", b1["alert_id"], "| no action on", b2["alert_id"], "-> advancing clock 61 s")
    print("timed out ->", review.sweep_timeouts(a, t0 + 61), "(routed to senior queue as 'escalate_senior'; never auto approve/decline)")
    print(a.db.execute("select alert_id,status,decision from reviews").fetchall())

if __name__ == "__main__":
    w = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in [("versions", scene_versions_rollback), ("rollback", scene_versions_rollback), ("fallback", scene_fallback), ("router", scene_router), ("review", scene_review)]:
        if w == "all" and name == "rollback": continue
        if w in ("all", name): fn()
