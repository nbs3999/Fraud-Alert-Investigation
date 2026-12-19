"""Version registry: versions are config files (policy + tool orchestration). Rollback = pointer flip, logged."""
from .config import p, load_json, save_json
F = p("config", "active_version.json")
def load_version(name): return load_json(p("config", f"{name}.json"))
def active():
    s = load_json(F); return s["active"]
def set_active(name, audit=None, reason=""):
    s = load_json(F); load_version(name)
    if s["active"] != name: s["history"].append(name)
    old, s["active"] = active(), name; save_json(F, s)
    if audit: audit.log("version.switched", None, frm=old, to=name, reason=reason)
    return name
def rollback(audit=None, reason="manual rollback"):
    s = load_json(F)
    if len(s["history"]) < 2: raise RuntimeError("nothing to roll back to")
    cur = s["history"].pop(); prev = s["history"][-1]
    old = s["active"]; s["active"] = prev; save_json(F, s)
    if audit: audit.log("version.rollback", None, frm=old, to=prev, reason=reason)
    return prev
