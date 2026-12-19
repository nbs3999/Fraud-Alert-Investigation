"""Layers 2 and 3: external systems, ingestion, events."""
import streamlit as st, pandas as pd
from ui import shared
S = shared.S(); data = S["data"]
st.title("Systems & events")
c = st.columns(4)
for col, (n, v, h) in zip(c, [("Transaction system", len(data["transactions"]), "records"), ("Device fingerprint", len({t["device_id"] for t in data["transactions"]}), "devices"),
                              ("Merchant risk", len(data["merchants"]), "merchants"), ("Case management", len(data["case_notes"]), "notes")]): col.metric(n, v, h, delta_color="off", border=True)
st.caption("Four synthetic mocks that return raw records (including PII). The tool gateway minimizes them. Inject timeouts on the **Reliability** page.")
st.subheader("Alert intake queue (validated, scope-locked)")
q = pd.DataFrame([{k: v for k, v in a.items() if k not in ("ground_truth", "scenario", "memo", "analyst_query")} for a in data["alerts"]])
st.dataframe(q, hide_index=True, width="stretch", height=240)
st.subheader("Event stream")
ev = S["audit"].events()
if not ev: st.info("No events yet. Investigate an alert.", icon=":material/inbox:")
else:
    e = pd.DataFrame(ev); e["time"] = pd.to_datetime(e["ts"], unit="s").dt.strftime("%H:%M:%S"); types = sorted(e["type"].unique())
    sel = st.pills("Event types", types, selection_mode="multi", default=types)
    st.dataframe(e[e["type"].isin(sel or types)].drop(columns=["ts"]).tail(300).iloc[::-1], hide_index=True, width="stretch")
