"""OpenRouter client (OpenAI-compatible). Open-weights models only. Disk cache for reproducible eval; outage simulation."""
import os, json, time, hashlib, re, requests
from .config import p, load_env
load_env()
URL = "https://openrouter.ai/api/v1/chat/completions"
class LLMError(Exception): pass

def extract_json(text):
    if not text: raise LLMError("empty response")
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try: return json.loads(text)
    except Exception: pass
    s, e = text.find("{"), text.rfind("}")
    if s >= 0 and e > s:
        try: return json.loads(text[s:e + 1])
        except Exception: pass
    raise LLMError("no valid JSON in response")

class LLMClient:
    def __init__(self, timeout=45, cache=True, min_gap=3.2):
        self.timeout, self.cache, self.min_gap, self.last = timeout, cache, min_gap, 0.0
        self.down = set()          # models simulated as down (use "*" for all)
        self.history = []          # every prompt sent (for PII scan / red-team evidence)
        os.makedirs(p("data", "cache"), exist_ok=True)

    def chat(self, model, messages, temperature=0.1, max_tokens=4000):
        if "*" in self.down or model in self.down: raise LLMError(f"{model} unavailable (simulated outage)")
        key = hashlib.sha256(json.dumps([model, messages, temperature], sort_keys=True).encode()).hexdigest()[:24]
        cp = p("data", "cache", key + ".json")
        self.history.append({"model": model, "messages": messages})
        if self.cache and os.path.exists(cp):
            r = json.load(open(cp)); r["cached"] = True; return r
        key_env = os.environ.get("OPENROUTER_API_KEY")
        if not key_env: raise LLMError("OPENROUTER_API_KEY not set")
        last = None
        for attempt in range(3):
            wait = self.min_gap - (time.time() - self.last)
            if wait > 0: time.sleep(wait)
            self.last = time.time(); t0 = time.time()
            try:
                r = requests.post(URL, headers={"Authorization": f"Bearer {key_env}"}, timeout=self.timeout,
                                  json={"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens})
                if r.status_code in (429, 502, 503): last = LLMError(f"HTTP {r.status_code}"); time.sleep(4 * (attempt + 1)); continue
                if r.status_code != 200: raise LLMError(f"HTTP {r.status_code}: {r.text[:200]}")
                m = r.json()["choices"][0]["message"]
                text = m.get("content") or ""
                if not text.strip(): last = LLMError("empty content"); continue
                out = {"text": text, "model": model, "latency": round(time.time() - t0, 2), "cached": False}
                if self.cache: json.dump(out, open(cp, "w"))
                return out
            except requests.RequestException as e: last = LLMError(f"network: {e}")
        raise last or LLMError("failed")
