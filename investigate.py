"""Trigger the full end-to-end flow for one alert from the command line.
Usage: python3 investigate.py A020 [v1|v2] [--signoff approve|decline|escalate] [--analyst NAME]
Flow: intake -> router -> plan -> gateway tool calls -> rules -> RAG -> brief -> guardrails -> review queue -> (optional) human sign-off.
Nothing is finalized without --signoff, and no money ever moves."""
import sys, json, argparse
from copilot.config import p, load_json
from copilot.audit import Audit
from copilot.systems import Systems
from copilot.agent import Agent
from copilot import versioning, review

ap = argparse.ArgumentParser(); ap.add_argument("alert_id"); ap.add_argument("version", nargs="?", default=None)
ap.add_argument("--signoff", choices=["approve", "decline", "escalate"]); ap.add_argument("--analyst", default="analyst_cli")
a = ap.parse_args()
data = {k: load_json(p("data", "synthetic", f"{k}.json")) for k in ["merchants", "customers", "transactions", "case_notes", "alerts"]}
alert = next((x for x in data["alerts"] if x["alert_id"] == a.alert_id), None)
if not alert: sys.exit(f"unknown alert {a.alert_id}; valid: A001..A{len(data['alerts']):03d}")
audit = Audit(p("data", "runtime", "audit.sqlite")); ver = a.version or versioning.active()
b = Agent(Systems(data), audit).run(alert, versioning.load_version(ver)); review.enqueue(audit, b)
print(f"\nALERT {b['alert_id']}  version={b['version']}  tier={b['tier']}  source={b['source']}  model={b['model_used']}  {b['seconds']}s")
print(f"RECOMMENDATION: {b['recommendation'].upper()}   (confidence {b.get('confidence')}, rule score {b['rule_score']})")
print("rationale:", b.get("rationale")); print("guardrail:", "; ".join(b["decision_reasons"]))
print("signals:", [(n, pts) for n, pts, _ in b["signals"]]); print("tools:", [t["tool"] for t in b["tool_calls"]], "| citations:", b.get("citations"))
if b["fallback_reason"]: print("FALLBACK:", b["fallback_reason"])
if a.signoff:
    review.sign_off(audit, b["alert_id"], a.signoff, a.analyst, "cli sign-off"); print(f"\nHUMAN SIGN-OFF recorded: {a.signoff} by {a.analyst} (simulated, no money moves)")
else: print("\nStatus: pending_human_review (60 s then it would go to the senior queue). Re-run with --signoff approve|decline|escalate.")
print("events:", audit.counts())
