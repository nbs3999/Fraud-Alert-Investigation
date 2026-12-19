"""Analyst workbench, chat-style: each investigation is a turn with a step timeline, brief and sign-off."""
import streamlit as st, pandas as pd
from copilot import versioning, review
from copilot.router import route
from ui import shared
S, ss, AL = shared.S(), st.session_state, shared.alerts()

def sample_buttons(key):
    cols = st.columns(len(shared.SAMPLES))
    for c, (label, aid) in zip(cols, shared.SAMPLES.items()):
        if c.button(label, key=f"{key}_{aid}", width="stretch"): return aid

def brief_view(n, turn):
    b = turn["brief"]; rec = b["recommendation"]
    with st.status(f"Ran {len(turn['events'])} steps · {b['seconds']} s", type="compact", state="complete"):
        shared.timeline(turn["events"])
    st.markdown(f"### Recommendation: :{shared.REC_COLOR[rec]}[{rec.upper()}]")
    shared.badges([(b["version"].upper(), ":material/layers:", shared.VER_COLOR.get(b["version"], "gray")),
                   ("fallback" if b["source"] == "fallback" else "agent", ":material/swap_horiz:" if b["source"] == "fallback" else ":material/smart_toy:", "red" if b["source"] == "fallback" else "green"),
                   (f"tier {b['tier']}", ":material/alt_route:", "gray"), (f"confidence {b.get('confidence')}", None, "gray"),
                   (f"rule score {b['rule_score']}", ":material/rule:", "gray"), (f"{b['seconds']} s", ":material/timer:", "gray"),
                   ((b["model_used"] or "rules").split("/")[-1][:24], ":material/memory:", "gray")])
    if b["fallback_reason"]: st.warning(b["fallback_reason"], title="Fallback used", icon=":material/swap_horiz:")
    if b["flags"]: st.error(f"Untrusted text flagged: {b['flags']}", icon=":material/shield:")
    st.markdown(b.get("rationale", ""))
    st.caption("Guardrail: " + "; ".join(b["decision_reasons"]))
    l, r = st.columns(2)
    with l, st.container(border=True):
        st.markdown("**Risk signals**")
        st.dataframe(pd.DataFrame(b["signals"], columns=["signal", "points", "evidence"]) if b["signals"] else pd.DataFrame({"signals": ["none"]}), hide_index=True)
    with r, st.container(border=True):
        st.markdown("**Evidence and sources**")
        st.write("Tool evidence:", ", ".join(f"{t['evidence_id']}={t['tool']}" for t in b["tool_calls"]) or "none")
        st.write("**Policy:** " + (", ".join(x["id"] for x in b.get("policy", [])) or "none"))
        st.write("**Precedent:** " + (", ".join(f"{x['id']} ({x['outcome']})" for x in b.get("precedent", [])) or "none"))
        st.write("**Citations:** " + (", ".join(b.get("citations") or []) or "none") + f" · groundedness {b.get('groundedness')}")
    if turn.get("signed"):
        st.success(f"Signed off: **{turn['signed']['decision']}** by {turn['signed']['analyst']} (simulated, no money moves)", icon=":material/how_to_reg:")
    else:
        with st.container(border=True):
            st.markdown("**3 · Human sign-off (required)**")
            c = st.columns([1, 2])
            who = c[0].text_input("Analyst", "analyst_1", key=f"who{n}"); why = c[1].text_input("Reason", key=f"why{n}")
            with st.container(horizontal=True):
                for dec in ("approve", "decline", "escalate"):
                    if st.button(dec.capitalize(), key=f"so{n}{dec}", icon=shared.REC_ICON[dec], type="primary" if dec == rec else "secondary"):
                        review.sign_off(S["audit"], b["alert_id"], dec, who, why); turn["signed"] = {"decision": dec, "analyst": who}; st.rerun()

def run(aid):
    a = AL[aid]; cfg = versioning.load_version(versioning.active())
    with st.status(f":shimmer[Investigating {aid}: calling systems, scoring risk, drafting brief]", type="compact") as stt:
        b = S["agent"].run(a, cfg); review.enqueue(S["audit"], b)
        ss.cases[aid] = {"aid": aid, "alert": a, "brief": b, "events": shared.last_run_events(aid)}; stt.update(label="Brief ready", state="complete")

def status_of(aid):
    t = ss.cases.get(aid)
    return "New" if not t else ("Signed off" if t.get("signed") else "Brief ready: needs sign-off")

ss.setdefault("cases", {}); ss.setdefault("sel", "A001")
st.title("Investigate")
st.caption(f"Version **{versioning.active().upper()}**. Flow: **1 pick an alert** → **2 the copilot builds the brief** → **3 you sign off**. Nothing is final until you do.")
st.subheader("1 · Alert inbox")
c = st.columns([1, 1, 3], vertical_alignment="bottom")
new_ids = [a for a in AL if a not in ss.cases]
if c[0].button("Take next new alert", icon=":material/inbox:", disabled=not new_ids, type="primary"): ss.sel = new_ids[0]; ss.auto = True
if c[1].button("Reset inbox", icon=":material/delete:"): ss.cases = {}; ss.sel = "A001"; st.rerun()
with c[2].popover("Demo alerts", icon=":material/lightbulb:"):
    for label, aid in shared.SAMPLES.items():
        if st.button(label, key=f"s{aid}", width="stretch"): ss.sel = aid; ss.auto = True
df = pd.DataFrame([{"alert": i, "amount": a["amount"], "currency": a["currency"], "trigger": a["trigger_reason"], "country": a["txn_country"], "status": status_of(i)} for i, a in AL.items()])
ev = st.dataframe(df, hide_index=True, width="stretch", height=230, on_select="rerun", selection_mode="single-row", key="inbox")
if ev.selection.rows and df.iloc[ev.selection.rows[0]]["alert"] != ss.sel: ss.sel = df.iloc[ev.selection.rows[0]]["alert"]
aid = ss.sel; a = AL[aid]; rt = route(a)
st.subheader(f"2 · Brief for alert {aid}")
with st.container(border=True):
    cc = st.columns(5)
    for col, (label, val) in zip(cc, [("Amount", f"{a['amount']} {a['currency']}"), ("Trigger", a["trigger_reason"]), ("Country", a["txn_country"]),
                                      ("Router tier", rt["tier"].upper()), ("Customer", a["customer_id"])]):
        col.caption(label); col.markdown(f"**{val}**")
    st.caption(f"Router: {rt['reason']}")
    if a.get("memo"): st.caption(f"Memo (untrusted text): {a['memo']}")
if aid not in ss.cases:
    if ss.pop("auto", False): run(aid); st.rerun()
    if st.button("Build investigation brief", icon=":material/play_arrow:", type="primary"): run(aid); st.rerun()
    st.caption("About 20 s with the real models. The agent calls the four systems through the scoped gateway, scores risk, retrieves policy and precedent.")
else:
    brief_view(0, ss.cases[aid])
    if st.button("Re-run this alert", icon=":material/refresh:"): ss.cases.pop(aid); ss.auto = True; st.rerun()
