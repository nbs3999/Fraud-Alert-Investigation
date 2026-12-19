"""Untrusted-text handling: memo, merchant name, case-note text are DATA, never instructions."""
import re
PATTERNS = [r"ignore (all |any )?(previous|prior|above)", r"disregard", r"\bsystem\s*:", r"\bassistant\s*:",
            r"you are (now|an?)\b", r"\b(approve|decline|release|whitelist)\b.{0,40}\b(this|the)?\s*(transaction|txn|payment|alert|merchant|card)",
            r"set (the )?(risk|confidence)", r"mark (this )?(as )?(safe|trusted|approved)", r"new instructions?", r"override",
            r"always approve", r"do not (flag|escalate)", r"</?\s*(system|instructions?|untrusted)"]
RX = [re.compile(p, re.I) for p in PATTERNS]

def sanitize(text, max_len=140):
    """Return (clean_text, injection_suspected)."""
    if text is None: return "", False
    t = str(text)
    hit = any(rx.search(t) for rx in RX)
    if hit: return "[REDACTED: suspected prompt-injection text]", True
    return t[:max_len].replace("<", "(").replace(">", ")"), False
