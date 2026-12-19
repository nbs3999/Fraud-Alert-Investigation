"""Layer 2: mock external systems. Return RAW records (including PII) so the gateway's minimization is real.
Failure injection: systems.failures['get_merchant_risk'] = 'timeout' | 'error'; systems.latency[tool] = seconds."""
import time
from collections import defaultdict
from datetime import datetime

class Systems:
    def __init__(self, data):
        self.customers = {c["customer_id"]: c for c in data["customers"]}
        self.merchants = {m["merchant_id"]: m for m in data["merchants"]}
        self.txns = data["transactions"]
        self.notes = defaultdict(list)
        for n in data["case_notes"]: self.notes[n["customer_id"]].append(n)
        self.dev_customers = defaultdict(set)      # device -> customers (graph adjacency)
        for t in self.txns: self.dev_customers[t["device_id"]].add(t["customer_id"])
        self.failures, self.latency = {}, {}

    def _gate(self, tool):
        if self.latency.get(tool): time.sleep(self.latency[tool])
        f = self.failures.get(tool)
        if f == "timeout": raise TimeoutError(f"{tool} timed out (simulated)")
        if f == "error": raise ConnectionError(f"{tool} unavailable (simulated)")

    def transactions(self, customer_id, days):
        self._gate("get_transactions")
        c = self.customers[customer_id]
        rows = [t for t in self.txns if t["customer_id"] == customer_id]
        return {"customer": dict(c), "transactions": [dict(t) for t in rows]}

    def device(self, device_id, customer_id):
        self._gate("get_device_fingerprint")
        c = self.customers[customer_id]
        known = device_id in c["devices"]
        return {"device_id": device_id, "known_for_customer": known, "first_seen_days_ago": 400 if known else 0,
                "emulator_flag": device_id in ("DX-01", "DX-02", "DX-03"), "os": "Android 14", "ip_address": "198.51.100.7",
                "owner_customer_ids": sorted(self.dev_customers.get(device_id, []))}

    def merchant(self, merchant_id):
        self._gate("get_merchant_risk")
        m = self.merchants[merchant_id]
        return {**m, "acquirer_contact": "ops@acquirer.test", "internal_notes": "n/a"}

    def case_notes(self, customer_id):
        self._gate("get_prior_case_notes")
        return [{**n, "analyst_name": "J. Analyst", "case_ref": "CASE-" + n["note_id"]} for n in self.notes.get(customer_id, [])]

    def velocity(self, customer_id, device_id):
        self._gate("get_velocity_features")
        now = datetime(2026, 12, 19, 12, 0, 0)
        n1h = sum(1 for t in self.txns if t["customer_id"] == customer_id and
                  0 <= (now - datetime.fromisoformat(t["ts"])).total_seconds() <= 3600)
        return {"txn_count_1h": n1h, "distinct_customers_on_device": len(self.dev_customers.get(device_id, [])),
                "other_customer_ids": sorted(self.dev_customers.get(device_id, []) - {customer_id})}
