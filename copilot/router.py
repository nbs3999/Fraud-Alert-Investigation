"""Model router. Policy lives in config/router.json (risk tier by trigger reason and amount)."""
from .config import p, load_json
def route(alert, cfg=None):
    cfg = cfg or load_json(p("config", "router.json"))
    high = alert["trigger_reason"] in cfg["high_triggers"] or alert["amount"] >= cfg["high_amount"]
    tier = "high" if high else "low"
    chain = [cfg["high_model"], cfg["low_model"]] if high else [cfg["low_model"], cfg["high_model"]]
    why = f"trigger={alert['trigger_reason']}, amount={alert['amount']} -> {tier} tier"
    return {"tier": tier, "chain": chain, "reason": why}
