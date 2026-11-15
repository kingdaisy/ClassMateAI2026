# Agent-only full-bank continuation

Status: **halted_by_user**. Completed **56/167** questions, including all errors and abstentions.

| System | Correct | Accuracy on completed questions | Answered | Abstained | Errors |
|---|---:|---:|---:|---:|---:|
| Course agent, Gemini 3.5 Flash Lite | 23/56 | 41.07% | 24 | 5 | 27 |
| Zia historical GPT-4o-mini | 133/167 | 79.64% | 167 | 0 | 0 |

The agent bank is incomplete. No full-bank accuracy difference against GPT-4o-mini is reported.

## Accounting and comparability

- One worker; at least 10 seconds between API invocation starts; at most 6 model invocation attempts per new question, including reviewer calls. SDK/service retries are disabled.
- All 20 prior pilot agent outcomes are retained, including its 9 errors. The remaining questions use a tighter six-call budget; the pilot used a sixteen-call ceiling. This is a mixed-budget aggregate, with cohort summaries below.
- No new OpenAI, direct-Gemini or fixed-workflow runs were made.
- GPT-4o-mini is a historical different-model baseline. Its raw per-question run records were not provided, so a paired significance test or per-question win/loss analysis is unavailable.
- The agent is course-only, uses real SQLite retrieval, and requires collected source evidence. The historical direct model answers from parametric knowledge. Accuracy is the MCQ key match; independent semantic/citation entailment ratings remain unfilled.
- Gold answers and grading information are used only by offline progress/reporting functions, never in model payloads or tool observations.

| Cohort | Completed | Correct | Accuracy | Mean model calls |
|---|---:|---:|---:|---:|
| pilot_max16 | 20 | 9 | 45.00% | 3.80 |
| continuation_max6 | 36 | 14 | 38.89% | 3.03 |

## Resource and evidence measurements

- Logical model calls: 185; reviewer calls: 28; reported total tokens: 514,836.
- Mean wall time per completed question: 25.37 s; wall-minus-recorded-client-pacing: 5.62 s. These are operational timings, not controlled model inference measurements.
- Maximum new invocation attempts in any question: 6 (cap 6).
- Model HTTP outcomes: {"http_503": 8, "http_402": 10}.
- Annotated-page hit counts: initial 19, accumulated 21, cited 7 / 48 eligible questions.
- Evidence recovery after an actual initial miss: 2/15 opportunities. Page hits do not prove claim support.

## Files

`manifest.json` freezes source/corpus/dataset hashes and transport settings. `runs.jsonl` contains only the new continuation outcomes; `combined-agent-runs.jsonl` includes prior pilot outcomes once each. `invocation-journal.jsonl` preserves per-call start/end metadata, including interrupted calls. `question-events.jsonl` and `progress.json` provide checkpoints. `analysis.json` includes all per-question scoring and separate cohorts. All previous service-failure experiments remain separate.
