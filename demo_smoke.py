import json, sys
from copilot.config import p, load_json
from copilot.audit import Audit
from copilot.systems import Systems
from copilot.agent import Agent
from copilot.versioning import load_version
data = {k: load_json(p("data","synthetic",f"{k}.json")) for k in ["merchants","customers","transactions","case_notes","alerts"]}
a = Audit(); ag = Agent(Systems(data), a)
al = data["alerts"][int(sys.argv[1])] if len(sys.argv) > 1 else data["alerts"][0]
b = ag.run(al, load_version(sys.argv[2] if len(sys.argv) > 2 else "v2"))
print(json.dumps({k: b[k] for k in b if k not in ("signals",)}, indent=1, default=str)); print(a.counts())
