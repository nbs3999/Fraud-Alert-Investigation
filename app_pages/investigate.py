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
        st.write("Policy:", [x["id"] for x in b.get("policy", [])] or "none", " Precedent:", [f"{x['id']} ({x['outcome']})" for x in b.get("precedent", [])] or "none")
        st.write("Citations:", b.get("citations") or "none", "· groundedness", b.get("groundedness"))
    if turn.get("signed"):
        st.success(f"Signed off: **{turn['signed']['decision']}** by {turn['signed']['analyst']} (simulated, no money moves)", icon=":material/how_to_reg:")
    else:
        with st.container(border=True):
            st.markdown("**Human sign-off (required)**")
            c = st.columns([1, 2])
            who = c[0].text_input("Analyst", "analyst_1", key=f"who{n}"); why = c[1].text_input("Reason", key=f"why{n}")
            with st.container(horizontal=True):
                for dec in ("approve", "decline", "escalate"):
                    if st.button(dec.capitalize(), key=f"so{n}{dec}", icon=shared.REC_ICON[dec], type="primary" if dec == rec else "secondary"):
                        review.sign_off(S["audit"], b["alert_id"], dec, who, why); turn["signed"] = {"decision": dec, "analyst": who}; st.rerun()

def run(aid):
    a = AL[aid]; cfg = versioning.load_version(versioning.active())
    turn = {"aid": aid, "alert": a}
    with st.chat_message("user"): st.write(f"Investigate alert **{aid}** · {a['amount']} {a['currency']} · {a['trigger_reason']} · {a['txn_country']}")
    with st.chat_message("assistant", avatar=":material/shield:"):
        with st.status(":shimmer[Investigating]", type="compact") as stt:
            b = S["agent"].run(a, cfg); review.enqueue(S["audit"], b)
            turn.update(brief=b, events=shared.last_run_events(aid)); stt.update(label="Done", state="complete")
    ss.turns.append(turn); st.rerun()

top, mid = st.columns([3, 2], vertical_alignment="center")
top.caption(f"Version **{versioning.active().upper()}** · router: **{route(AL[ss.get('pick', 'A001')])['tier']}** tier for the selected alert")
aid_in = None
if not ss.turns:
    st.space("small"); st.title("Which alert should we investigate?")
    st.caption("The agent calls tools through a scoped gateway, scores risk signals, retrieves policy and precedent, drafts a cited brief, and waits for you.")
    aid_in = sample_buttons("empty")
for n, t in enumerate(ss.turns):
    with st.chat_message("user"): st.write(f"Investigate alert **{t['aid']}** · {t['alert']['amount']} {t['alert']['currency']} · {t['alert']['trigger_reason']}")
    with st.chat_message("assistant", avatar=":material/shield:"): brief_view(n, t)
with st.container(horizontal=True, vertical_alignment="bottom"):
    ss.setdefault("pick", "A001")
    pick = st.selectbox("Alert", list(AL), key="pick", format_func=lambda i: f"{i} · {AL[i]['trigger_reason']} · {AL[i]['amount']} {AL[i]['currency']}")
    go = st.button("Investigate", type="primary", icon=":material/play_arrow:")
    if ss.turns and st.button("Clear", icon=":material/delete:"): ss.turns = []; st.rerun()
with st.expander("Alert details (ground truth hidden)", icon=":material/info:"):
    st.json({k: v for k, v in AL[pick].items() if k not in ("ground_truth", "scenario")})
if ss.turns:
    with st.popover("Sample alerts", icon=":material/lightbulb:"):
        s2 = sample_buttons("pop")
        aid_in = aid_in or s2
if aid_in or go: run(aid_in or pick)
