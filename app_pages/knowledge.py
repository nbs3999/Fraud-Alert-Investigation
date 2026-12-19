"""Layer 7: knowledge vault, retrieval indexes, graph, metadata DB."""
import streamlit as st, pandas as pd
from collections import defaultdict
from copilot.config import p, load_json
from copilot import versioning
from copilot.rag import Retriever
from ui import shared
S = shared.S(); data = S["data"]
st.title("Knowledge & data")
t1, t2, t3, t4 = st.tabs(["Knowledge vault", "Retrieval indexes", "Graph", "Metadata DB"])
with t1:
    st.caption("`policies/fraud_policy.md`: one clause per rule, versioned in git."); st.markdown(open(p("policies", "fraud_policy.md")).read())
with t2:
    st.caption("Two **separate** BM25 indexes (policy clauses, case precedents) with a precision-first cutoff. A wrong precedent is worse than none.")
    st.dataframe(pd.DataFrame(load_json(p("data", "synthetic", "precedents.json"))), hide_index=True, width="stretch")
    sig = st.pills("Try a retrieval: pick signals", ["new_device", "high_risk_merchant", "emulator_device", "foreign_country", "velocity_burst", "device_shared", "injection_attempt", "prior_confirmed_fraud", "device_change_confirmed"], selection_mode="multi")
    if sig:
        pol, pr = Retriever(versioning.load_version(versioning.active())["rag"]).query(sig)
        l, r = st.columns(2)
        with l, st.container(border=True):
            st.markdown("**Policy hits**")
            for x in pol: st.write(f"`{x['id']}` score {x['score']}: {x['text'][:140]}")
            if not pol: st.caption("none")
        with r, st.container(border=True):
            st.markdown("**Precedent hits**")
            for x in pr: st.write(f"`{x['id']}` ({x['outcome']}) score {x['score']}")
            if not pr: st.caption("none (precision-first cutoff)")
with t3:
    st.caption("Customer–device adjacency. A device shared across cards is a ring signal, exposed to the agent only as counts through the gateway.")
    dc = defaultdict(set)
    for t in data["transactions"]: dc[t["device_id"]].add(t["customer_id"])
    shared_d = {d: sorted(c) for d, c in dc.items() if len(c) >= 2}
    st.metric("Devices shared by 2+ customers", len(shared_d), border=True)
    if shared_d:
        st.graphviz_chart("graph G { rankdir=LR; bgcolor=transparent; node [fontsize=10,color=\"#8b949e\",fontcolor=\"#FAFAFA\"]; edge [color=\"#8b949e\"];\n" +
                          "\n".join(f'"{d}" [shape=box,color="#eb6263"]; ' + "".join(f'"{c}" -- "{d}"; ' for c in cs) for d, cs in shared_d.items()) + "}")
with t4:
    st.caption("SQLite: events and reviews (the audit trail). `data/runtime/` is gitignored.")
    c = st.columns(5)
    for col, (k, v) in zip(c, data.items()): col.metric(k, len(v), border=True)
    st.write("Event counts this runtime", S["audit"].counts())
