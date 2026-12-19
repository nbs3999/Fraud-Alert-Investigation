"""Layers 8+10: alert rules over eval results + live events. Auto-correction may only move to a SAFER state (rollback / fallback)."""
import json, os
from .config import p
RULES = {"fn_rate_max": 0.05, "p95_seconds_max": 60, "fallback_rate_max": 0.30, "review_backlog_age_s_max": 60}
def kpi_alerts(k, rules=RULES):
    out = []
    if k.get("false_negative_rate (fraud approved)", 0) > rules["fn_rate_max"]: out.append(("critical", "False-negative rate above target", "rollback_to_previous_version"))
    if k.get("time_to_brief_p95_s", 0) > rules["p95_seconds_max"]: out.append(("warning", "p95 time-to-brief over 60 s", "route_to_low_tier_or_fallback"))
    if k.get("fallback_rate", 0) > rules["fallback_rate_max"]: out.append(("warning", "Fallback rate high", "check_models_and_tools"))
    return out
def backlog(audit, now, rules=RULES):
    rows = audit.db.execute("select alert_id,created_ts from reviews where status='pending'").fetchall()
    ages = [now - c for _, c in rows]
    return {"depth": len(rows), "oldest_age_s": round(max(ages), 1) if ages else 0, "breach": bool(ages) and max(ages) > rules["review_backlog_age_s_max"]}
def auto_correct(new_k, base_k, audit=None):
    """If the active version's FN rate regressed vs the previous version, flip back. Never loosens thresholds."""
    from . import versioning
    fn = "false_negative_rate (fraud approved)"
    if new_k.get(fn, 0) > base_k.get(fn, 0) + 0.05:
        return versioning.rollback(audit, "auto-correction: FN regression")
    return None
def load_results():
    d = p("eval", "results"); r = {}
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.endswith(".json"): r[f[:-5]] = json.load(open(os.path.join(d, f)))
    return r
