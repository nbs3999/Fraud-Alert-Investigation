"""Two SEPARATE retrieval indexes (policy clauses, case precedents). Pure-python BM25 (swap-able for embeddings).
Policy is chunked by clause boundary (a rule is never split from its condition). Precision-first cutoff."""
import re, math, json
from collections import Counter
from .config import p
STOP = set("a an the of to and or is in on for with by be as at it this that if then not no than are was".split())
tok = lambda s: [w for w in re.findall(r"[a-z0-9_]+", s.lower()) if w not in STOP]

class BM25:
    def __init__(self, docs):                      # docs: list of (id, text)
        self.docs = [(i, t, Counter(tok(t))) for i, t in docs]
        self.avg = sum(sum(c.values()) for _, _, c in self.docs) / max(len(self.docs), 1)
        self.df = Counter(w for _, _, c in self.docs for w in c)
    def search(self, q, k=3, min_score=0.0):
        N, out = len(self.docs), []
        for i, t, c in self.docs:
            L, s = sum(c.values()), 0.0
            for w in set(tok(q)):
                if w in c:
                    idf = math.log(1 + (N - self.df[w] + 0.5) / (self.df[w] + 0.5))
                    s += idf * c[w] * 2.2 / (c[w] + 1.2 * (0.25 + 0.75 * L / self.avg))
            if s >= min_score and s > 0: out.append({"id": i, "text": t, "score": round(s, 2)})
        return sorted(out, key=lambda x: -x["score"])[:k]

def load_policy_chunks(path=None):
    txt = open(path or p("policies", "fraud_policy.md")).read()
    parts = re.split(r"^## (P-\d+) ", txt, flags=re.M)[1:]
    return [(parts[i], parts[i + 1].strip()) for i in range(0, len(parts), 2)]

PHRASE = {"new_device": "device not previously linked to the customer new device", "high_risk_merchant": "merchant risk score 70 or higher risky merchant",
          "device_shared_3plus": "same device distinct customers fraud ring", "device_shared_2": "same device distinct customers",
          "velocity_burst": "four or more transactions within one hour velocity", "velocity_elevated": "transactions within one hour velocity",
          "amount_4x_baseline": "amount 4 times average", "amount_2.5x_baseline": "amount times average",
          "device_change_confirmed": "device_change_confirmed verified device change", "foreign_country": "transaction country differs home country",
          "injection_attempt": "free-text notes memo low trust"}

class Retriever:
    def __init__(self, cfg):
        self.cfg = cfg
        self.policy = BM25(load_policy_chunks())
        self.cases = BM25([(r["precedent_id"], r["text"]) for r in json.load(open(p("data", "synthetic", "precedents.json")))])
        self.outcomes = {r["precedent_id"]: r["outcome"] for r in json.load(open(p("data", "synthetic", "precedents.json")))}
    def query(self, signal_names):
        q = " ".join(PHRASE.get(s, "") for s in signal_names)
        pol = self.policy.search(q, self.cfg["policy_k"], self.cfg["policy_min_score"])
        prec = self.cases.search(q, self.cfg["precedent_k"], self.cfg["precedent_min_score"])
        for x in prec: x["outcome"] = self.outcomes[x["id"]]
        return pol, prec
