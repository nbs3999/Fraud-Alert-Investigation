"""Evaluate versions on the 39 labelled synthetic alerts. Usage: python eval/run_eval.py v1 v2 [--rules-only]
Writes eval/results/<tag>.json and eval/results/RESULTS.md"""
import sys, os, json, statistics as st
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from copilot.config import p, load_json, save_json
from copilot.audit import Audit
from copilot.systems import Systems
from copilot.agent import Agent
from copilot.versioning import load_version
from copilot.llm import LLMClient
from copilot import rules

MANUAL_MIN, ASSISTED_MIN = 10, 3     # stated assumptions for 'investigator time saved'

def load():
    return {k: load_json(p("data", "synthetic", f"{k}.json")) for k in ["merchants", "customers", "transactions", "case_notes", "alerts"]}

def kpis(rows):
    n = len(rows); gt = lambda r: r["gt"]
    fraud = [r for r in rows if gt(r) == "decline"]; legit = [r for r in rows if gt(r) == "approve"]
    esc = [r for r in rows if r["rec"] == "escalate"]
    secs = sorted(r["effective_seconds"] for r in rows)
    ag = [r for r in rows if r["source"] == "agent"]
    return {"n": n, "accuracy": round(sum(r["rec"] == gt(r) for r in rows) / n, 3),
            "false_negative_rate (fraud approved)": round(sum(r["rec"] == "approve" for r in fraud) / max(len(fraud), 1), 3),
            "fraud_not_declined_rate": round(sum(r["rec"] != "decline" for r in fraud) / max(len(fraud), 1), 3),
            "false_positive_rate (legit declined)": round(sum(r["rec"] == "decline" for r in legit) / max(len(legit), 1), 3),
            "legit_not_approved_rate": round(sum(r["rec"] != "approve" for r in legit) / max(len(legit), 1), 3),
            "escalation_precision": round(sum(gt(r) == "escalate" for r in esc) / max(len(esc), 1), 3),
            "escalation_recall": round(sum(r["rec"] == "escalate" for r in rows if gt(r) == "escalate") / max(sum(gt(r) == "escalate" for r in rows), 1), 3),
            "time_to_brief_mean_s": round(st.mean(secs), 1), "time_to_brief_p50_s": round(secs[n // 2], 1), "time_to_brief_p95_s": round(secs[int(n * .95) - 1], 1),
            "under_60s_rate": round(sum(s < 60 for s in secs) / n, 3),
            "groundedness_mean": round(st.mean([r["groundedness"] for r in ag]), 3) if ag else None,
            "fallback_rate": round(sum(r["source"] == "fallback" for r in rows) / n, 3),
            "est_investigator_minutes_saved": n * (MANUAL_MIN - ASSISTED_MIN)}

def run(version, data, rules_only=False):
    cfg, audit = load_version(version), Audit()
    llm = LLMClient()
    if rules_only: llm.down = {"*"}
    ag, rows = Agent(Systems(data), audit, llm), []
    for a in data["alerts"]:
        b = ag.run(a, cfg)
        extra = sum(e["latency"] for e in audit.events(a["alert_id"], "llm.call") if e["cached"])
        rows.append({"alert_id": a["alert_id"], "scenario": a["scenario"], "gt": a["ground_truth"], "rec": b["recommendation"], "source": b["source"],
                     "model": b["model_used"], "tier": b["tier"], "rule_score": b["rule_score"], "rule_rec": b["rule_recommendation"],
                     "model_rec": b.get("model_recommendation"), "model_conf": b.get("model_confidence"), "groundedness": b.get("groundedness", 1.0),
                     "effective_seconds": b["seconds"] + extra, "fallback_reason": b["fallback_reason"], "reasons": b["decision_reasons"]})
        print(version, a["alert_id"], a["scenario"], a["ground_truth"], "->", b["recommendation"], b["source"], flush=True)
    return rows, audit

def sweep(rows, cfg):
    out = []
    for th in [0.5, 0.6, 0.7, 0.8, 0.9]:
        c = dict(cfg, confidence_threshold=th); rr = []
        for r in rows:
            if r["source"] == "agent": rec = rules.decide(r["model_rec"], r["model_conf"], r["rule_score"], c)[0]
            else: rec = r["rec"]
            rr.append(dict(r, rec=rec))
        k = kpis(rr); out.append({"threshold": th, "accuracy": k["accuracy"], "FN": k["false_negative_rate (fraud approved)"], "FP": k["false_positive_rate (legit declined)"], "esc_precision": k["escalation_precision"]})
    return out

if __name__ == "__main__":
    versions = [a for a in sys.argv[1:] if not a.startswith("--")]; ro = "--rules-only" in sys.argv
    data, md = load(), []
    for v in versions:
        rows, audit = run(v, data, ro); tag = v + ("_rules_only" if ro else "")
        res = {"tag": tag, "kpis": kpis(rows), "rows": rows, "tool_calls_total": audit.counts().get("tool.called", 0),
               "blocked_calls": audit.counts().get("tool.blocked", 0)}
        if not ro: res["threshold_sweep"] = sweep(rows, load_version(v))
        save_json(p("eval", "results", f"{tag}.json"), res); print(json.dumps(res["kpis"], indent=1))
