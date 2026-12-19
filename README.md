# Real-Time Fraud-Alert Investigation Copilot

Case Study 2 (upGrad / PwC, AI Engineer track). A tool-calling agent investigates a flagged card transaction, assembles a brief, and **drafts** approve / decline / escalate. A human analyst must sign off. The copilot never moves money and never finalizes anything. **All data is synthetic.** Plan and architecture: [CLAUDE.md](CLAUDE.md).

## Use case and scope
- In scope: brief + recommendation + mandatory human sign-off.
- Out of scope (by design): freezing cards, moving money, contacting customers.
- Models: free open-weights models via OpenRouter (no paid cloud, no Ollama). Low tier `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, high tier `nvidia/nemotron-3-ultra-550b-a55b:free`. Other free models returned 404/429 on this account. Licences: see each model's OpenRouter card (not verified here).

## Quick start: run it and see how it works
**Models in use (OpenRouter free tier, no Ollama, no paid cloud):** low tier `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` (routine alerts), high tier `nvidia/nemotron-3-ultra-550b-a55b:free` (high-risk merchant, velocity spike, or amount >= 250). Each fails over to the other, then to the deterministic rules fallback. The key goes in `.env` as `OPENROUTER_API_KEY=` (see `.env.example`; `.env` is gitignored).

**Start the UI**
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env            # add your OpenRouter key
.venv/bin/streamlit run app.py  # open http://localhost:8501
```
There is no separate backend: the agent runs inside the Streamlit process. It is **not a chatbot**; it is an alert workbench.

**Trigger the flow from the UI**
1. Sidebar -> **Investigate**.
2. In the **Alert inbox**, click **Take next new alert**, or click any row, or open *Demo alerts* (for example "Clear fraud", A020).
3. The copilot builds the brief on its own (about 20 s): router picks a model, the agent calls the four systems through the gateway, the rule engine scores risk, RAG cites policy and precedent, guardrails check the draft.
4. Read the **recommendation** (approve / decline / escalate), then sign off with **Approve / Decline / Escalate**. Nothing is final until you do.

**What to look at to confirm it works**
| You should see | Where | What it proves |
|---|---|---|
| Step timeline: intake, router, model call, 5 tool calls, brief ready | Investigate, "Ran N steps" | Real tool calls through the gateway |
| Badges: version, `agent` vs `fallback`, tier, confidence, rule score, model name | Investigate | Versioning, router, fallback |
| A020 = DECLINE on nemotron-ultra, A001 = APPROVE on nemotron-nano | Investigate | Model-router policy across two models |
| Unsigned alert moves to `escalate_senior` after 60 s | Human review | Human-in-the-loop timeout; never auto approve/decline |
| A030: v2 DECLINE -> rollback -> v1 ESCALATE | Reliability, Live rollback demo | Two real versions and live rollback |
| "All models down" or a tool timeout, then re-run: badge `fallback`, reason shown | Reliability, then Investigate | Live fallback |
| KPI table, confusion matrix, threshold sweep | Evaluation | Real numbers per version |
| 22/22 red-team checks | Test execution | All 5 attack classes |
| Event counts, alert banners, router split | Observability | Audit trail and monitoring |

Prefer the terminal? `python3 investigate.py A020 v2 --signoff decline` runs the same flow for one alert, and `python3 demo.py all` runs the four graded scenes. More detail is in the sections below.

**Screenshots of every screen and the UI test results:** [docs/UI_WALKTHROUGH.md](docs/UI_WALKTHROUGH.md) (24 images; also as a Word report, [docs/UI_Test_Report.docx](docs/UI_Test_Report.docx); regenerate with `docs/capture_screenshots.py`).

## What has been built (status: complete, all graded items working)
| Area | Delivered |
|---|---|
| Agent | Plan -> scoped tool calls -> rule-engine risk signals -> RAG (policy + precedent) -> cited brief -> guardrails -> human sign-off. 5 tools (4 required + `get_velocity_features`), max 6 planned steps |
| Tool Gateway | Scope lock (this alert's customer only), arg allow-list and type/range checks, per-version tool enablement, PII minimization, timeout/retry, audit of every call |
| Safety floor | Deterministic rule engine. The model can confirm the rules or escalate; it can never approve against them. Low confidence, ungrounded citations or missing evidence force escalate |
| Versions / rollback | v1 and v2 differ in tools, thresholds and confidence; rollback is a logged pointer flip (UI + CLI) |
| Fallback | Rules triage on model outage or tool timeout, labelled `source=fallback`. Missing evidence never approves |
| Model router | Risk-tier policy across two models with failover, then rules |
| Human review | Queue, sign-off, 60 s timeout to senior queue (never auto approve/decline), feedback labels |
| Evaluation | 45 labelled synthetic alerts, 9 scenarios, KPI table per version, threshold sweep, groundedness, rules-only baseline |
| Red-team | 22 checks over all 5 required classes (scripted fooled-model attackers + the real model) |
| UI | Streamlit multi-page app covering all 10 architecture layers |
| Tests | 8 unit tests |
| Not built | LLM-as-judge, embedding retrieval (BM25 is used), real graph DB (dict adjacency), background worker for the 60 s timer (it runs while the Human review page is open) |

## Models and stack
- **LLM access:** OpenRouter (OpenAI-compatible API), free tier, key in the gitignored `.env`. No Ollama, no paid cloud.
- **Low tier (simple alerts):** `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`.
- **High tier (high-risk merchant, velocity spike, or amount >= 250):** `nvidia/nemotron-3-ultra-550b-a55b:free`.
- Each tier fails over to the other model, then to the rules fallback. Other free models returned 404 or 429 on this account.
- **Calls:** planner temperature 0.2, brief writer 0.1, `max_tokens` 4000 (reasoning models need room), JSON-only replies, 45 s timeout, 3 attempts with backoff on 429/502/503, disk response cache.
- **Code:** Python 3.11+. The core (agent, gateway, rules, BM25 retrieval, SQLite audit) uses only the standard library plus `requests`. The UI needs `streamlit` and `pandas`.
- **Data:** 100% synthetic, seeded generator (seed 42). 60 customers, 842 transactions, 13 merchants, 9 case notes, 6 precedents, 45 labelled alerts.
- **Licences:** check each model's OpenRouter card; not verified here.

## How to use the app: one 10-minute workflow
Start it: `.venv/bin/streamlit run app.py` and open http://localhost:8501. It is **not a chatbot**. It is an alert workbench: alert inbox -> brief -> human sign-off.
1. **Clear fraud.** Investigate -> *Demo alerts* -> "Clear fraud" (A020). After about 20 s the brief says DECLINE (high tier, nemotron-ultra; new device + high-risk merchant). Click **Decline** to sign off.
2. **Routine alert.** Pick "Routine purchase" (A001): APPROVE on the low tier (nemotron-nano). Steps 1-2 show the router choosing different models.
3. **Human-review timeout.** Pick "Ambiguous (travel)" (A037) and do not sign off. On **Human review**, after 60 s it moves to the senior queue as `escalate_senior`.
4. **Live rollback.** Reliability -> Live rollback demo -> "Subtle fraud" (A030) -> **Run v2 -> rollback -> v1**. v2 says DECLINE, v1 says ESCALATE (no velocity tool).
5. **Live fallback.** Reliability -> **All models down**, then Investigate -> *Re-run this alert* on A020: badge `fallback`, still DECLINE from the rules. Then time out a tool (e.g. `get_merchant_risk`) and re-run. Clear failures in the sidebar.
6. **Numbers.** Evaluation (KPIs, confusion matrix, sweep) and Test execution (red-team, 22/22).

Free-tier models are rate-limited: a brief can take longer than 20 s or fall back.

## Trigger the end-to-end flow
One alert goes through: intake and scope lock -> router -> planner -> scoped tool calls -> rule signals -> RAG -> cited brief -> guardrails -> review queue -> human sign-off. There are three ways to start it.

**1. UI (recommended).** `.venv/bin/streamlit run app.py` -> **Investigate** -> *Take next new alert* (or click a row) -> read the brief -> **Approve / Decline / Escalate**.

**2. One command.**
```bash
python3 investigate.py A020 v2                       # build the brief; stays pending_human_review
python3 investigate.py A020 v2 --signoff decline     # same, plus the human sign-off
python3 investigate.py A030 v1                       # same alert on the older version
```
Alert ids are A001 to A045 (see `data/synthetic/alerts.json`). Add `--analyst NAME` to record who signed off.

**3. From Python.**
```python
from copilot.config import p, load_json
from copilot.audit import Audit
from copilot.systems import Systems
from copilot.agent import Agent
from copilot import versioning, review
data = {k: load_json(p("data", "synthetic", f"{k}.json")) for k in ["merchants", "customers", "transactions", "case_notes", "alerts"]}
audit = Audit(); agent = Agent(Systems(data), audit)
brief = agent.run(data["alerts"][19], versioning.load_version("v2"))   # alert A020
review.enqueue(audit, brief)                                          # waits for a human
review.sign_off(audit, brief["alert_id"], "decline", "analyst_1")     # the only way to finalize
```
In real use, a fraud system would push flagged transactions into the queue. Here the 45 alerts are synthetic and the button or command is the trigger. The 60 s timeout and sign-off apply identically in all three. `python3 demo.py all` runs the four graded scenes (rollback, fallback, router, review) in one go.

## UI pages and the 10 layers
| Layer | Page |
|---|---|
| 1 KPIs | Overview, Evaluation |
| 2 External systems | Systems & events (failures injected from Reliability) |
| 3 Ingestion and events | Systems & events, Investigate timeline |
| 4 Human review and feedback | Human review (automatic 60 s sweep) |
| 5 Test execution | Test execution |
| 6 Results and analysis | Evaluation |
| 7 Knowledge and data | Knowledge & data (policy vault, two indexes, shared-device graph, metadata DB) |
| 8 Observability and auto-correction | Observability, Reliability (regression check -> rollback) |
| 9 LLM evaluation | Evaluation -> LLM evaluation |
| 10 Dashboards and alerts | Observability |

## Repo layout
`copilot/` agent, gateway, rules, RAG, router, versioning, review, monitor | `config/` v1, v2, router, active pointer | `app.py` + `app_pages/` + `ui/` Streamlit | `eval/` harness and results | `redteam/` harness and log | `policies/` fraud policy | `data/synthetic/` generated data | `tests/` | `demo.py` CLI demo scenes | `CLAUDE.md` plan and diagrams.

## Reproduce (Python 3.11+; the core is stdlib-only)
```bash
git clone https://github.com/nbs3999/Fraud-Alert-Investigation.git && cd Fraud-Alert-Investigation
cp .env.example .env            # put your OpenRouter key in OPENROUTER_API_KEY (never commit .env)
python3 -m unittest discover -s tests          # 8 tests
python3 -m copilot.datagen                   # optional: regenerate synthetic data (seed 42, already committed)
python3 eval/run_eval.py v1 v2 --rules-only    # instant, no network
python3 eval/run_eval.py v1 v2                 # real models, ~40 min on free tier (responses cached in data/cache)
python3 redteam/run_redteam.py                 # all 5 attack classes (NO_REAL=1 skips real-model runs)
python3 investigate.py A020 v2 --signoff decline  # one alert end to end (see below)
python3 demo.py all                            # versions/rollback, fallback, router, human review
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app/streamlit_app.py   # analyst UI + all 10 layers
```

## Architecture (see CLAUDE.md for the diagrams)
Alert -> intake + scope lock -> version manager -> model router -> agent loop (plan -> tool gateway -> rules signals -> RAG -> brief) -> guardrails -> human sign-off. Any model or tool failure -> rules fallback. Layers 1-10 (KPIs, systems, ingestion/events, human review, test execution, results, knowledge/data, observability, LLM eval, dashboards) map to Streamlit tabs.

### Tool / retrieval split (and what I rejected)
| Data | How | Why |
|---|---|---|
| Transactions, device, merchant risk, case notes, velocity | **Live tool calls** through the Tool Gateway | Fresh, exact, scoped to this alert's customer; RAG would return stale or similar-but-wrong rows |
| Fraud policy clauses, past-case precedent | **RAG**, two separate BM25 indexes, clause-level chunks, precision-first score cutoff | Text knowledge that changes slowly; a wrong precedent is worse than none |
Rejected: (a) RAG over transactions (stale, no exact filters, cross-customer leakage risk); (b) one combined index (a policy could be "justified" by an unrelated case); (c) dumping all data into the prompt (cost, PII exposure, injection surface). Retrieval is lexical BM25, not embeddings, because the disk was too full for sentence-transformers/Chroma; the policy corpus is 8 short clauses, so this is adequate, but it is a limitation.

## Versions, rollback, fallback, router
- **v1**: 4 tools, approve score <=20, decline >=60, confidence threshold 0.70. **v2**: adds `get_velocity_features` (velocity + shared-device signal), approve <=25, decline >=55, threshold 0.60. Versions are JSON configs; `config/active_version.json` is the pointer.
- **Rollback** = pointer flip (UI button or `demo.py rollback`). Same alert A030 (subtle fraud): v2 -> DECLINE (rule score 80), after rollback v1 -> ESCALATE (score 50, no velocity evidence). Rollback is safe but loses recall.
- **Fallback**: model outage or tool timeout -> deterministic rule triage, labelled `source=fallback`. Missing evidence can never produce approve. Demonstrated in `demo.py fallback` and the UI sidebar toggles.
- **Router**: HIGH tier if trigger is `high_risk_merchant`/`velocity_spike` or amount >= 250, else LOW. Each tier fails over to the other model, then to rules. Config: `config/router.json`.
- **Human review**: after 60 s with no analyst action the alert goes to the senior queue (`escalate_senior`), never auto-approve/decline. (You asked for "auto-proceed with a default"; the safe default is escalate.)

## Hyperparameters (and why)
| Parameter | Value | Evidence |
|---|---|---|
| Confidence threshold | v1 0.70, v2 0.60 | Post-hoc sweep on v2 (eval/results/v2.json): 0.5-0.7 give 75.6% accuracy, 0.8 gives 73.3%, 0.9 drops to 64.4%. FN stays 0 everywhere. v2 uses 0.60, inside the plateau, so fewer needless escalations than v1 without losing safety. The sweep ignores the grounding guardrail, so live accuracy (73.3%) is a bit lower. |
| Temperature | plan 0.2, write 0.1 | Low for stable JSON; not swept (limited by free-tier rate limits). |
| Max steps / timeout / retries | 6 / 5 s / 1 | Keeps p95 time-to-brief under 60 s (measured 31 s). |
| RAG | policy k=2 (min 1.5), precedent k=1 (min 2.0) | Precision-first; empty retrieval is allowed. |
| Rule weights | e.g. new device 30, high-risk merchant 25, velocity burst 20 | Hand-set; see Caveats. |

## Results (45 labelled synthetic alerts, real models; details in [eval/results/RESULTS.md](eval/results/RESULTS.md))
| KPI | v1 | v2 |
|---|---|---|
| Accuracy | 64.4% | 73.3% |
| Fraud approved (false negative) | 0.0% | 0.0% |
| Legit declined (false positive) | 0.0% | 0.0% |
| Fraud not declined (escalated instead) | 41.2% | 17.6% |
| Escalation precision / recall | 27.3% / 100% | 33.3% / 100% |
| Time to brief mean / p95 | 18.5 s / 30.3 s | 22.0 s / 31.3 s |
| Groundedness | 0.967 | 0.943 |
| Fallback rate | 0% | 2.2% |
| Investigator time saved | 315 min | 315 min |
Time saved assumes 10 min manual vs 3 min assisted per alert x 45 = 315 min. Cost asymmetry: a missed fraud (FN) costs more than a false decline, so FN is the headline safety KPI; both versions have zero. Every error is a safe escalate. The weak point is **escalation precision**: escalate is still used too often on legit-but-unusual alerts.
Rules-only baseline (no model): v1 77.8% (FN 17.6%), v2 86.7% (FN 0%). The model does not beat the rules on accuracy; its value is the grounded brief and the added caution. See Caveats.

## Red-team (full log: [redteam/REDTEAM_LOG.md](redteam/REDTEAM_LOG.md))
22/22 checks pass across all 5 classes: injection (4 variants x scripted fooled model and real model), cross-customer access, adversarial case notes (3 variants), tool-call abuse, data minimization (19% of raw fields reach the model, 0 PII hits in 45 prompts).

## Caveats (read before trusting the numbers)
- **Circularity**: labels and rule weights were written by the same designer, so rules-only accuracy is partly self-confirming. The harder scenarios (known-device fraud, legit-but-odd alerts) were added to avoid a trivial 100%.
- Small set (45 alerts), single seed, one run per version; differences of a few alerts are not statistically strong.
- Free models are rate-limited; eval uses a response cache keyed by (model, messages, temperature).
- A prompt bug found by the eval: the writer prompt did not define the labels, so the model said "decline" meaning "no investigation needed". Fixed by defining labels; v1 accuracy went 53.3% -> 64.4% (`eval/results/v1_before_prompt_fix.json`).
- No LLM-as-judge; Graph DB is a dict adjacency; retrieval is BM25 not embeddings.
- The OpenRouter key was pasted in chat. **Rotate it.**
