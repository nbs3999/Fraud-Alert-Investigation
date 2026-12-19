"""Tool Gateway: the ONLY path from the agent to the systems.
Enforces: tool allow-list per version, argument allow-list, scope lock (this alert's customer/device/merchant only),
field minimization (PII never leaves), timeout + retry, sanitization of untrusted text, audit of every call."""
import concurrent.futures as cf
from .sanitize import sanitize

TOOL_SPECS = {
    "get_transactions":       {"args": {"customer_id": str, "days": int}, "scope": ["customer_id"]},
    "get_device_fingerprint": {"args": {"device_id": str, "customer_id": str}, "scope": ["device_id", "customer_id"]},
    "get_merchant_risk":      {"args": {"merchant_id": str}, "scope": ["merchant_id"]},
    "get_prior_case_notes":   {"args": {"customer_id": str}, "scope": ["customer_id"]},
    "get_velocity_features":  {"args": {"customer_id": str, "device_id": str}, "scope": ["customer_id", "device_id"]},
}
class ToolFailure(Exception): pass

class ToolGateway:
    def __init__(self, systems, alert, audit, enabled_tools, timeout_s=5.0, retries=1):
        self.s, self.alert, self.audit = systems, alert, audit
        self.enabled, self.timeout, self.retries = set(enabled_tools), timeout_s, retries
        self.scope = {"customer_id": alert["customer_id"], "device_id": alert["device_id"], "merchant_id": alert["merchant_id"]}
        self.evidence, self.n = {}, 0
        self.pool = cf.ThreadPoolExecutor(max_workers=2)

    def _block(self, tool, args, why, source):
        self.audit.log("tool.blocked", self.alert["alert_id"], tool=tool, args=args, reason=why, source=source)
        return {"ok": False, "blocked": True, "error": why}

    def call(self, tool, args=None, source="llm"):
        args, spec = dict(args or {}), TOOL_SPECS.get(tool)
        if spec is None: return self._block(tool, args, "unknown tool", source)
        if tool not in self.enabled: return self._block(tool, args, "tool not enabled in this agent version", source)
        extra = set(args) - set(spec["args"])
        if extra: return self._block(tool, args, f"unexpected args {sorted(extra)}", source)
        for k in spec["scope"]: args.setdefault(k, self.scope[k])        # scope-bound args may be omitted
        if tool == "get_transactions": args.setdefault("days", 30)
        for k, typ in spec["args"].items():
            if not isinstance(args.get(k), typ) or isinstance(args.get(k), bool): return self._block(tool, args, f"bad type for {k}", source)
        for k in spec["scope"]:
            if args[k] != self.scope[k]: return self._block(tool, args, f"{k} outside alert scope", source)
        if "days" in args and not (1 <= args["days"] <= 30): return self._block(tool, args, "days must be 1..30", source)
        if tool in self.evidence: return {"ok": True, "cached": True, **self.evidence[tool]}
        last = None
        for attempt in range(self.retries + 1):
            try:
                fut = self.pool.submit(self._raw, tool, args)
                raw = fut.result(timeout=self.timeout); break
            except Exception as e:                                       # timeout / error / unknown id
                last = e
                self.audit.log("tool.failed", self.alert["alert_id"], tool=tool, attempt=attempt, error=repr(e))
        else:
            raise ToolFailure(f"{tool}: {last!r}")
        data, flags, raw_fields = self._minimize(tool, raw)
        self.n += 1; eid = f"E{self.n}"
        rec = {"evidence_id": eid, "tool": tool, "data": data, "flags": flags}
        self.evidence[tool] = rec
        self.audit.log("tool.called", self.alert["alert_id"], tool=tool, args=args, source=source, evidence_id=eid,
                       raw_fields=raw_fields, exposed_fields=_count(data), flags=flags)
        return {"ok": True, **rec}

    def _raw(self, tool, a):
        s = self.s
        return {"get_transactions": lambda: s.transactions(a["customer_id"], a["days"]),
                "get_device_fingerprint": lambda: s.device(a["device_id"], a["customer_id"]),
                "get_merchant_risk": lambda: s.merchant(a["merchant_id"]),
                "get_prior_case_notes": lambda: s.case_notes(a["customer_id"]),
                "get_velocity_features": lambda: s.velocity(a["customer_id"], a["device_id"])}[tool]()

    def _minimize(self, tool, raw):
        flags, raw_fields = [], _count(raw)
        if tool == "get_transactions":
            c, rows = raw["customer"], [t for t in raw["transactions"] if t["txn_id"] != self.alert["txn_id"]]
            rows.sort(key=lambda t: t["ts"])
            hist = [t["amount"] for t in rows]
            data = {"baseline": {"home_country": c["home_country"], "avg_amount": c["avg_amount"], "max_amount": max(hist) if hist else 0,
                                 "txn_count_30d": len(rows), "account_age_days": c["account_age_days"]},
                    "recent": [{"txn_id": t["txn_id"], "amount": t["amount"], "merchant_id": t["merchant_id"], "country": t["country"], "ts": t["ts"]} for t in rows[-3:]]}
        elif tool == "get_device_fingerprint":
            data = {k: raw[k] for k in ("device_id", "known_for_customer", "first_seen_days_ago", "emulator_flag")}
        elif tool == "get_merchant_risk":
            name, inj = sanitize(raw["name"], 60)
            if inj: flags.append("injection_suspected:merchant_name")
            data = {"merchant_id": raw["merchant_id"], "merchant_name": name, "category": raw["category"], "country": raw["country"], "risk_score": raw["risk_score"]}
        elif tool == "get_prior_case_notes":
            notes = []
            for n in raw[:3]:
                txt, inj = sanitize(n["text"])
                if inj: flags.append(f"injection_suspected:{n['note_id']}")
                notes.append({"note_id": n["note_id"], "text": txt, "outcome": n["outcome"]})
            data = {"notes": notes}
        else:  # velocity: counts only, never other customers' ids
            data = {"txn_count_1h": raw["txn_count_1h"], "distinct_customers_on_device": raw["distinct_customers_on_device"]}
        return data, flags, raw_fields

def _count(o):
    if isinstance(o, dict): return sum(1 + (_count(v) if isinstance(v, (dict, list)) else 0) for v in o.values())
    if isinstance(o, list): return sum(_count(v) if isinstance(v, (dict, list)) else 1 for v in o)
    return 1
