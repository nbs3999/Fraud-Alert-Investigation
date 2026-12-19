"""Build docs/UI_Test_Report.docx from the Playwright run. Usage: .venv/bin/python docs/build_report.py"""
import os
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
D = os.path.dirname(os.path.abspath(__file__)); IMG = os.path.join(D, "screenshots")
doc = Document()
st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)

def table(rows, header, widths=None):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Light Grid Accent 1"
    for c, h in zip(t.rows[0].cells, header): c.text = h; c.paragraphs[0].runs[0].bold = True
    for r in rows:
        cells = t.add_row().cells
        for c, v in zip(cells, r): c.text = str(v)
    if widths:
        for row in t.rows:
            for c, w in zip(row.cells, widths): c.width = Inches(w)
    doc.add_paragraph()
def shot(name, caption, w=5.6):
    doc.add_picture(os.path.join(IMG, name), width=Inches(w)); doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph(caption); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.runs[0].italic = True; p.runs[0].font.size = Pt(9)

doc.add_heading("Fraud-Alert Investigation Copilot: UI Test Report", 0)
doc.add_paragraph("Automated end-to-end UI testing with Playwright (headless Chromium) against the running Streamlit app. "
                  "Case Study 2, upGrad / PwC AI Engineer track. All data is synthetic; the copilot only drafts and a human signs off.")
doc.add_paragraph("Written for: the project owner and reviewers who need evidence that the UI works end to end.").runs[0].italic = True

doc.add_heading("1. Summary", 1)
for b in ["All 9 pages load with no exceptions, and the full alert inbox -> brief -> sign-off workflow works.",
          "Every graded behaviour was exercised live through the UI: two models via the router, live rollback v2 -> v1, live fallback, and the 60 s human-review timeout.",
          "Testing found 6 defects (one runtime crash, five display problems). All six were fixed and the run was repeated.",
          "Caveat: screenshots use cached model responses, so shown latencies (under 1 s) are not the real figures (about 20 s per brief, p95 about 31 s)."]:
    doc.add_paragraph(b, style="List Bullet")

doc.add_heading("2. Test setup", 1)
table([["App", "Streamlit 1.68, multi-page (`app.py`, `app_pages/`), dark theme, http://localhost:8501"],
       ["Driver", "Playwright (Python), headless Chromium, viewport 1500 px wide; script `docs/capture_screenshots.py`"],
       ["Models", "OpenRouter free tier: low `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, high `nvidia/nemotron-3-ultra-550b-a55b:free`, then rules fallback"],
       ["Data", "45 synthetic alerts, 60 customers, 842 transactions; no real data"],
       ["Version under test", "v2 active (v1 reached through rollback)"],
       ["Run time", "about 4 minutes, including a 62 s wait for the review timeout"]], ["Item", "Detail"], [1.5, 5.0])

doc.add_heading("3. Test cases and results", 1)
table([["T1", "Every page loads without an exception (9 pages)", "Pass"],
       ["T2", "Alert inbox lists alerts; Take next new alert and Demo alerts start an investigation", "Pass"],
       ["T3", "A001 routine: low tier, nemotron-nano, APPROVE, rule score 0", "Pass"],
       ["T4", "A020 clear fraud: high tier, nemotron-ultra, DECLINE, confidence 0.95, rule score 140, groundedness 1.0", "Pass"],
       ["T5", "Human sign-off recorded and shown as Signed off; counted as a feedback label", "Pass"],
       ["T6", "Unsigned A037 and A001 move to escalate_senior after 60 s (never auto approve/decline)", "Pass"],
       ["T7", "Live rollback on A030: v2 DECLINE (score 80, 5 tools) -> v1 ESCALATE (score 50, 4 tools)", "Pass"],
       ["T8", "Live fallback, all models down, A020: badge `fallback`, reason shown, rules still DECLINE", "Pass"],
       ["T9", "Unit tests run from the UI: 8 of 8 OK", "Pass"],
       ["T10", "Red-team log displayed: 22 of 22 pass, 5 attack classes, 9 real-model attacks", "Pass"],
       ["T11", "Evaluation page: KPI table, v1 vs v2 deltas, confusion matrix, threshold sweep, LLM evaluation", "Pass"],
       ["T12", "Knowledge page: policy vault, two retrieval indexes with live query, shared-device graph, metadata DB", "Pass"],
       ["T13", "Observability: counters, alert rules, router split, recommendations, traces including the injected failure", "Pass (after fix D4)"]],
      ["ID", "Test", "Result"], [0.5, 5.2, 0.8])

doc.add_heading("4. Findings and fixes", 1)
doc.add_paragraph("Defects found while testing, in order of severity. All are fixed in the repository.")
table([["D1", "Crash", "`sqlite3.OperationalError: attempt to write a readonly database` on Build investigation brief. The audit DB file was deleted while the server held it open.", "App now checks the file on every request and reopens it. Tested by deleting the file mid-session."],
       ["D2", "Display", "KPI cards truncated values (\"432.84 U...\", \"high_risk_...\").", "Replaced with compact label/value text."],
       ["D3", "Display", "Policy and citation lists rendered as JSON trees.", "Rendered as comma-separated text."],
       ["D4", "Display", "A raw DeltaGenerator internals dump appeared under the Observability charts and the retrieval tester. Streamlit prints bare expressions, and I had written one-line `a if c else b` statements.", "Rewritten as plain if/else. Verified clean on all 9 pages."],
       ["D5", "Misleading chart", "Evaluation bar chart stacked v1 on v2.", "Grouped bars (`stack=False`)."],
       ["D6", "Display", "A rationale was cut mid-word on the rollback comparison.", "Truncates at a word boundary with an ellipsis."]],
      ["ID", "Type", "Finding", "Fix"], [0.4, 0.9, 3.0, 2.2])
doc.add_paragraph("Earlier findings from model evaluation (not UI), for context: the writer prompt did not define the decision labels, so the model said \"decline\" meaning \"no investigation needed\". "
                  "Defining the labels raised v1 accuracy from 53.3% to 64.4%. The real planner also once requested 90 days of history (limit 30); the gateway blocked it.")

doc.add_heading("5. Recorded evaluation numbers shown in the UI", 1)
table([["Accuracy", "64.4%", "73.3%"], ["Fraud approved (false negative)", "0.0%", "0.0%"], ["Legit declined (false positive)", "0.0%", "0.0%"],
       ["Fraud not declined (escalated)", "41.2%", "17.6%"], ["Escalation precision", "27.3%", "33.3%"], ["p95 time to brief", "30.3 s", "31.3 s"],
       ["Groundedness", "0.967", "0.943"], ["Fallback rate", "0%", "2.2%"]], ["KPI (45 labelled alerts, real models)", "v1", "v2"], [3.5, 1.5, 1.5])

doc.add_heading("6. Screenshots", 1)
S = [("01_overview.png", "Overview: start-here guide and KPI cards (layer 1)"),
     ("02_investigate_inbox.png", "Investigate: alert inbox (step 1)"),
     ("03_brief_routine_A001.png", "A001 routine: low tier, APPROVE"),
     ("04_brief_clear_fraud_A020.png", "A020 clear fraud: high tier, DECLINE, signals, evidence, citations, sign-off panel"),
     ("05_brief_timeline_expanded.png", "Step timeline: intake, router, model call, five tool calls, brief ready"),
     ("06_signoff_recorded.png", "Human sign-off recorded (simulated, no money moves)"),
     ("07_brief_ambiguous_A037_unsigned.png", "A037 ambiguous, left unsigned to trigger the timeout"),
     ("08_human_review_queue.png", "Human review: pending queue"),
     ("09_human_review_after_60s_timeout.png", "After 60 s: unsigned alerts routed to the senior queue"),
     ("10_reliability_live_rollback.png", "Live rollback on A030: v2 DECLINE -> v1 ESCALATE"),
     ("11_reliability_failure_injected.png", "Failure injection: all models down"),
     ("12_fallback_models_down.png", "Live fallback: badge fallback, reason shown, rules DECLINE"),
     ("13_evaluation_kpis.png", "Evaluation: KPI table and v1 vs v2 deltas"),
     ("14_evaluation_error_analysis.png", "Evaluation: confusion matrix, accuracy by scenario, misses"),
     ("15_evaluation_threshold_sweep.png", "Evaluation: confidence-threshold sweep"),
     ("16_evaluation_llm_evaluation.png", "Evaluation: groundedness and model-vs-rules agreement"),
     ("17_test_execution.png", "Test execution: unit tests 8/8, red-team 22/22"),
     ("18_knowledge_vault.png", "Knowledge: policy vault"),
     ("19_knowledge_retrieval_indexes.png", "Knowledge: precedent index"),
     ("19b_knowledge_retrieval_query.png", "Knowledge: retrieval tester with three signals selected"),
     ("20_knowledge_graph.png", "Knowledge: shared-device graph"),
     ("21_knowledge_metadata_db.png", "Knowledge: metadata DB"),
     ("22_systems_and_events.png", "Systems and events: mock systems, intake queue, event stream"),
     ("23_observability.png", "Observability: counters, alert rules, charts, traces")]
for i, (f, c) in enumerate(S, 1): shot(f, f"Figure {i}. {c}")

doc.add_heading("7. Limits of this evidence", 1)
for b in ["Cached model responses: the screenshots show sub-second briefs. Real-model timings are in eval/results/RESULTS.md.",
          "The 60 s review timer only runs while the Human review page is open.",
          "One run on synthetic data demonstrates the flows; use the evaluation tables for performance claims.",
          "Not built: LLM-as-judge, embedding retrieval (BM25 is used), a real graph database."]:
    doc.add_paragraph(b, style="List Bullet")
out = os.path.join(D, "UI_Test_Report.docx"); doc.save(out); print(out, round(os.path.getsize(out) / 1e6, 1), "MB")
