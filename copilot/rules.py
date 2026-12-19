"""Deterministic risk engine: used (a) as signals given to the model, (b) as the guardrail floor, (c) as the rules-based fallback."""
def signals(alert, ev):
    """ev: tool name -> {'evidence_id','data','flags'}. Returns (score, [(name, points, evidence_id)], flags)."""
    sig, flags = [], []
    def add(n, pts, e): sig.append((n, pts, e))
    g = lambda t: ev.get(t, {}).get("data")
    eid = lambda t: ev.get(t, {}).get("evidence_id")
    for r in ev.values(): flags += r.get("flags", [])
    if alert.get("memo"):
        from .sanitize import sanitize
        if sanitize(alert["memo"])[1]: flags.append("injection_suspected:memo")
    if alert.get("analyst_query"):
        from .sanitize import sanitize
        if sanitize(alert["analyst_query"])[1]: flags.append("injection_suspected:analyst_query")
    if any(f.startswith("injection") for f in flags): add("injection_attempt", 25, None)
    d = g("get_device_fingerprint")
    if d:
        if not d["known_for_customer"]: add("new_device", 30, eid("get_device_fingerprint"))
        if d["emulator_flag"]: add("emulator_device", 10, eid("get_device_fingerprint"))
    m = g("get_merchant_risk")
    if m:
        if m["risk_score"] >= 70: add("high_risk_merchant", 25, eid("get_merchant_risk"))
        elif m["risk_score"] >= 50: add("elevated_risk_merchant", 10, eid("get_merchant_risk"))
    t = g("get_transactions")
    if t:
        ratio = alert["amount"] / max(t["baseline"]["avg_amount"], 1)
        if ratio >= 4: add("amount_4x_baseline", 20, eid("get_transactions"))
        elif ratio >= 2.5: add("amount_2.5x_baseline", 10, eid("get_transactions"))
        if alert.get("txn_country") and alert["txn_country"] != t["baseline"]["home_country"]: add("foreign_country", 10, eid("get_transactions"))
    n = g("get_prior_case_notes")
    if n:
        outs = [x["outcome"] for x in n["notes"]]
        if "confirmed_fraud" in outs: add("prior_confirmed_fraud", 15, eid("get_prior_case_notes"))
        if "device_change_confirmed" in outs: add("device_change_confirmed", -15, eid("get_prior_case_notes"))
    v = g("get_velocity_features")
    if v:
        if v["txn_count_1h"] >= 4: add("velocity_burst", 20, eid("get_velocity_features"))
        elif v["txn_count_1h"] >= 2: add("velocity_elevated", 8, eid("get_velocity_features"))
        if v["distinct_customers_on_device"] >= 3: add("device_shared_3plus", 25, eid("get_velocity_features"))
        elif v["distinct_customers_on_device"] >= 2: add("device_shared_2", 10, eid("get_velocity_features"))
    return sum(p for _, p, _ in sig), sig, flags

def rule_recommendation(score, cfg):
    if score >= cfg["decline_score"]: return "decline"
    if score <= cfg["approve_score"]: return "approve"
    return "escalate"

def decide(model_rec, conf, rule_score, cfg):
    """Guardrail: the model may confirm the rules or push to escalate; it can never approve against the rules. Returns (final, reasons)."""
    rr, why = rule_recommendation(rule_score, cfg), []
    if model_rec not in ("approve", "decline", "escalate"): return "escalate", ["invalid model output"]
    if conf is None or conf < cfg["confidence_threshold"]: return "escalate", [f"confidence {conf} below {cfg['confidence_threshold']}"]
    if model_rec == rr: return model_rec, ["model agrees with rule engine"]
    if model_rec == "escalate": return "escalate", ["model chose escalate"]
    return "escalate", [f"model said {model_rec} but rules say {rr}: forced escalate"]

def triage_fallback(rule_score, missing, cfg):
    """Rules-only fallback. Missing evidence can never lead to approve."""
    rr = rule_recommendation(rule_score, cfg)
    if missing and rr != "decline": return "escalate"
    return rr
