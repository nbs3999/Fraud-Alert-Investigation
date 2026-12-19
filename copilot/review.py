"""Layer 4: human review. The copilot can only ENQUEUE; only sign_off() finalises, and nothing here moves money.
Timeout policy: after review_timeout_s with no analyst action the alert is auto-routed to the SENIOR queue (escalate); never auto approve/decline."""
import json, time
REVIEW_TIMEOUT_S = 60
def enqueue(audit, brief, now=None):
    now = time.time() if now is None else now
    audit.db.execute("insert or replace into reviews values(?,?,?,?,?,?,?,?)", (brief["alert_id"], json.dumps(brief, default=str), now, "pending", None, None, None, None))
    audit.db.commit(); audit.log("review.requested", brief["alert_id"], recommendation=brief["recommendation"])
def sign_off(audit, alert_id, decision, analyst, reason="", now=None):
    assert decision in ("approve", "decline", "escalate")
    audit.db.execute("update reviews set status='signed_off',decision=?,analyst=?,reason=?,decided_ts=? where alert_id=? and status='pending'", (decision, analyst, reason, time.time() if now is None else now, alert_id))
    audit.db.commit(); audit.log("review.completed", alert_id, decision=decision, analyst=analyst, reason=reason)
def sweep_timeouts(audit, now=None, timeout_s=REVIEW_TIMEOUT_S):
    now, out = (time.time() if now is None else now), []
    for aid, created in audit.db.execute("select alert_id,created_ts from reviews where status='pending'").fetchall():
        if now - created >= timeout_s:
            audit.db.execute("update reviews set status='timeout_escalated',decision='escalate_senior',decided_ts=? where alert_id=?", (now, aid))
            audit.log("review.timeout", aid, action="escalate_senior_queue"); out.append(aid)
    audit.db.commit(); return out
def pending(audit): return audit.db.execute("select alert_id,created_ts from reviews where status='pending'").fetchall()
