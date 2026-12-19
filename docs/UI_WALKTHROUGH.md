# UI walkthrough and test evidence

Every screenshot below was captured automatically from the **running app** by `docs/capture_screenshots.py` (Playwright, headless Chromium, 1500 px wide). The script follows the same workflow a person would: pick alerts, build briefs, sign off, wait out the 60 s timeout, roll back, inject failures, and open every page. To regenerate:

```bash
.venv/bin/streamlit run app.py &                 # app on :8501
.venv/bin/python docs/capture_screenshots.py     # about 4 minutes (includes a 62 s wait for the review timeout)
```

Models: OpenRouter free tier. Low tier `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, high tier `nvidia/nemotron-3-ultra-550b-a55b:free`, then the rules fallback. Briefs show times of well under 1 s because the screenshots were taken with cached model responses (the original real-model runs took about 20 s each); the cache is keyed by model, prompt and temperature.

## Test result summary
| Check | Result |
|---|---|
| Every page loads with no exception (headless, 9 pages) | Pass |
| Alert inbox -> brief -> sign-off flow (A001, A020, A037) | Pass |
| Router sends A020 (high-risk merchant) to nemotron-ultra, A001 to nemotron-nano | Pass |
| 60 s review timeout moves unsigned alerts to `escalate_senior` | Pass (A001, A037) |
| Live rollback A030: v2 DECLINE -> v1 ESCALATE | Pass |
| Live fallback with all models down (A020): `source=fallback`, DECLINE from rules | Pass |
| Unit tests (button on Test execution page) | 8/8 OK |
| Red-team (last full run, real model included) | 22/22 pass |
| Recorded eval, 45 alerts | v1 64.4%, v2 73.3% accuracy; 0% fraud approved, 0% legit declined |

Bugs found while testing the UI and fixed: (1) a stale SQLite handle after the audit DB was deleted under a running server ("readonly database"); (2) KPI cards truncating values ("432.84 U..."); (3) policy and citation lists rendered as JSON trees; (4) Streamlit "magic" printing a raw internals dump under the Observability charts and in the retrieval tester, caused by one-line `a if c else b` statements; (5) the evaluation chart stacked v1 on v2.

## 1. Overview (layer 1: KPIs)
Start-here guide, then KPI cards per version.

![Overview](screenshots/01_overview.png)

## 2. Investigate: alert inbox -> brief -> sign-off (layers 2, 3, 4)
The inbox lists the flagged alerts and their status.

![Alert inbox](screenshots/02_investigate_inbox.png)

**Routine alert (A001):** low tier, APPROVE, rule score 0.

![Routine brief](screenshots/03_brief_routine_A001.png)

**Clear fraud (A020):** high tier (nemotron-ultra), DECLINE, confidence 0.95, rule score 140. Risk signals, the evidence ids E1..E5, policy P-001/P-003, precedent PR-01, and the citations are all shown. Groundedness is 1.0.

![Fraud brief](screenshots/04_brief_clear_fraud_A020.png)

The step timeline (intake, router, model call, five tool calls through the gateway, brief ready):

![Timeline](screenshots/05_brief_timeline_expanded.png)

Human sign-off recorded (simulated, no money moves):

![Signed off](screenshots/06_signoff_recorded.png)

**Ambiguous alert (A037)**, left unsigned on purpose to trigger the timeout:

![Ambiguous brief](screenshots/07_brief_ambiguous_A037_unsigned.png)

## 3. Human review (layer 4)
Pending alerts wait for an analyst:

![Queue](screenshots/08_human_review_queue.png)

After 60 s with no action, the page (which polls every 5 s) moves them to the senior queue. They are never auto-approved or auto-declined. The signed-off A020 counts as a feedback label (analyst agrees 1/1).

![Timeout](screenshots/09_human_review_after_60s_timeout.png)

## 4. Reliability: versions, rollback, fallback, router
**Live rollback.** The same alert A030 runs on v2 (DECLINE, rule score 80, 5 tools), the pointer flips back, and it runs on v1 (ESCALATE, rule score 50, 4 tools). The version table shows what differs.

![Rollback](screenshots/10_reliability_live_rollback.png)

**Failure injection.** "All models down" turns on the sidebar warning.

![Failure injected](screenshots/11_reliability_failure_injected.png)

**Live fallback.** Re-running A020 with all models down: badge `fallback`, the reason is shown, and the rules still produce DECLINE (score 140). Confidence is `None` because no model wrote the brief.

![Fallback](screenshots/12_fallback_models_down.png)

## 5. Evaluation (layers 6 and 9)
KPI table for every run (real models, rules-only baselines, the pre-prompt-fix run) and the v1 vs v2 deltas:

![KPIs](screenshots/13_evaluation_kpis.png)

Confusion matrix, accuracy by scenario, and the list of misses (all safe escalates):

![Error analysis](screenshots/14_evaluation_error_analysis.png)

Confidence-threshold sweep:

![Sweep](screenshots/15_evaluation_threshold_sweep.png)

LLM evaluation: groundedness, model-vs-rules agreement, fallback rate:

![LLM evaluation](screenshots/16_evaluation_llm_evaluation.png)

## 6. Test execution (layer 5)
Unit tests run from the UI (8/8 OK), and the red-team log: 22/22 across 5 attack classes, 9 of them against the real model.

![Test execution](screenshots/17_test_execution.png)

## 7. Knowledge and data (layer 7)
Policy vault (one clause per rule):

![Vault](screenshots/18_knowledge_vault.png)

The two separate retrieval indexes, with the precedent corpus:

![Indexes](screenshots/19_knowledge_retrieval_indexes.png)

Retrieval tester: picking signals returns policy clauses and (only above the cutoff) precedents:

![Retrieval query](screenshots/19b_knowledge_retrieval_query.png)

Shared-device graph (five devices, each shared by several customers, which is the ring signal):

![Graph](screenshots/20_knowledge_graph.png)

Metadata DB:

![Metadata](screenshots/21_knowledge_metadata_db.png)

## 8. Systems and events (layers 2 and 3)
Mock systems, the validated intake queue, and the filterable event stream:

![Systems and events](screenshots/22_systems_and_events.png)

## 9. Observability and dashboard (layers 8 and 10)
Counters, alert rules, events by type, router split across the two models, recommendations, time to brief, and traces including the injected model failure and the fallback:

![Observability](screenshots/23_observability.png)

## Limits of this evidence
- Screenshots use cached model responses, so the shown latency is not the real 20 s per brief. The real-model timings are in `eval/results/RESULTS.md` (p95 about 31 s).
- The 60 s timer only runs while the Human review page is open.
- The screenshots are from one run on synthetic data. They show the flows working, not statistical performance; use the evaluation tables for that.
