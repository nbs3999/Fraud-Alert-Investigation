# Evaluation results
45 labelled synthetic alerts (scenarios: legit_routine 12, legit_large 4, legit_new_device_confirmed 3, fraud_clear 10, fraud_subtle 4, ambiguous_new_device 3, ambiguous_travel 3, legit_hard 3, fraud_hard_known_device 3). Files: `v1.json`, `v2.json` (real models), `*_rules_only.json` (no model), `v1_before_prompt_fix.json` (earlier prompt), `demo_output.txt`.

| KPI | v1 rules-only | v2 rules-only | v1 real | v2 real |
|---|---|---|---|---|
| Accuracy | 77.8% | 86.7% | 64.4% | 73.3% |
| Fraud approved (FN) | 17.6% | 0% | 0% | 0% |
| Legit declined (FP) | 0% | 0% | 0% | 0% |
| Escalation precision | n/a | 50.0% | 27.3% | 33.3% |
| p95 time to brief | ~0 s | ~0 s | 30.3 s | 31.3 s |
| Groundedness | n/a | n/a | 0.967 | 0.943 |
| Tool calls / blocked | | | 180 / 1 | 225 / 0 |

## Analysis
- **Safety:** neither real-model version approved a fraud or declined a legitimate customer. Guardrails turn disagreement into escalate.
- **v1 vs v2:** v2 fixes the 4 `fraud_subtle` alerts (escalate -> decline) because the velocity tool adds +30 rule points, and resolves several routine alerts. Both versions escalate the 3 `fraud_hard_known_device` alerts instead of declining; v1's rules alone would approve them (the rules-only FN of 17.6%), so the model's escalation is what protects v1.
- **Remaining misses (12 in v2, all safe escalates):** 6 routine/large/confirmed-device legit alerts where the model's confidence fell below 0.6-0.7 or a citation was ungrounded; 3 `legit_hard` and 3 `fraud_hard_known_device` alerts that are genuinely ambiguous without context.
- **Rules beat the model on accuracy** here because labels and rules share a designer (circularity). The model contributes a cited brief and extra caution, not better labels.
- **Threshold sweep (v2):** accuracy 75.6% at 0.5-0.7, 73.3% at 0.8, 64.4% at 0.9; FN 0 throughout. Keep 0.60.
- **Prompt bug:** before defining labels in the writer prompt, v1 scored 53.3% because the model used "decline" to mean "no investigation needed" on several routine alerts.
- **Rollback:** v2 does not regress on these numbers, so rollback is demonstrated as a control (A030: DECLINE -> ESCALATE), not justified by a metric drop. The auto-correction check would trigger only if v2's FN rate exceeded v1's by more than 5 points.
