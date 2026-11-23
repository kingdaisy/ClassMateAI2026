# Compact NVIDIA efficiency pilot

Historical plan; completed/superseded. The active pair and future dataset queue are in
[the final-project plan](../../agent/FINAL_PROJECT_TESTING_PLAN.md). Preserve all pilot artifacts.

User approved a compact subset of course12 for Lightning, Bolt and MiniMax Flash.
Selected before new-model calls: coe001 (diagnosis), coe003 (numerical reasoning),
coe006 (source reconciliation), coe012 (evidence/causality boundary). Original wording,
options and offline rubrics are unchanged. Four cases per model, twelve designated runs.

Use the revised agent and the same 3,179-passage corpus; course-only, identical temperature,
output/retry/action/call budgets. Run providers sequentially in Lightning/Bolt/MiniMax order,
preserving the existing shared NVIDIA admission path and 10 RPM / 16,000 TPM / 1,000 RPD
ceilings. No attempts to saturate or exceed provider quotas. No default model/limit change.

Small runner extension: select model keys at preparation, report actual dataset size/model list,
and allowlist response quota/retry headers. Two new tests failed before their implementation;
full suite now has 162 tests. Review this narrow diff before the source freeze.

Freeze source/dataset/corpus/settings; append each outcome once and preserve errors/missing
rows. Record tokens, calls, schema/submission/reviewer failures, API latency and pacing separately.
Actual per-model service quota is reported only if exposed by the service/account; an error-free
pilot under our local caps is not a measurement of maximum service throughput. Context-window
specifications come from the previously checked NVIDIA model cards (1M / 66K / 262K).

Use the matching four saved Super outcomes as a historical reference, clearly labeled as such.
Semantic accuracy remains separately unrated; saved rubrics permit independent assessment.
Finish with raw answers/traces, comparison report, quota observations and an admission audit.
Keep this follow-up local; the user requested testing, not another remote publication.
