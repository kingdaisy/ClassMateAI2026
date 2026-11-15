# Halted live comparison: 20 matched questions

Run stopped at the user’s request. All three systems completed the same 20 of the planned 30 questions (60 completed system runs). One next direct-Gemini question may have been interrupted before its trace was saved; the remaining 30 planned system records are not completed. No new model requests are being started.

All live systems used **gemini-3.5-flash-lite**, the same question/option text, temperature 0 and 4,096 output-token ceiling. Retrieval conditions shared the same 3,179-passage SQLite corpus. All completed errors and abstentions remain in accuracy denominators.

| System | Correct / completed | Accuracy | Answered | Abstained | Errors | Model calls / question |
|---|---:|---:|---:|---:|---:|---:|
| direct-gemini | 19/20 | 95% | 20 | 0 | 0 | 1.00 |
| fixed-workflow | 5/20 | 25% | 5 | 9 | 6 | 1.85 |
| course-agent | 9/20 | 45% | 9 | 2 | 9 | 3.80 |

Zia’s historical GPT-4o-mini reference is **133/167 = 79.6%**. It was not rerun. Its different full-bank denominator, model and prompt prevent a matched comparison against this stopped 20-question subset. No OpenAI calls were made.

## Measured differences

- Agent versus fixed workflow: **+4 correct answers, +20 percentage points**, but 9 errors versus 6 and 3.80 calls/question versus 1.85. Paired outcomes: 5 questions only the agent got right, 1 only the fixed workflow got right, 4 both got right, 10 neither got right.
- Agent versus direct Gemini: **−10 correct answers, −50 percentage points**, with 3.8× as many logical model calls. Direct Gemini got every question the agent got right; the agent rescued none of direct Gemini’s mistakes.
- All 9 returned agent answers and all 5 returned fixed-workflow answers matched MCQ gold labels. Their lower all-item accuracy comes from coverage failures and errors, not wrong returned choices in this subset. This does not establish that every explanation is fully supported.

## Errors and failure modes

- Fixed workflow: 5 citation-format validation failures and 1 terminal HTTP 503 failure.
- Agent: 5 submission-budget failures after rejection, and 4 terminal model-service failures. There were 5 HTTP 503 responses across its calls; one was recovered rather than becoming a terminal error.
- No HTTP 429 occurred in the paced completed records. Pacing was one request start every five seconds with one worker, below the observed 15/minute quota.
- Agent rejection feedback included 14 inline-marker mismatches, 5 claim-text/citation mapping mismatches, 4 empty cited-ID lists, 1 missing cited-ID list, 2 disabled-calculator attempts, and 1 missing query. Counts are observations, not distinct failed questions.
- The course-only agent selected 23 searches, 1 page read, 2 calculator attempts (disabled), 34 submissions, and 2 abstentions. Thus many extra turns repaired formatting rather than conducting broader research.

## Resource use

| System | Logical calls | Reviewer calls | Reported tokens | Mean wall time, paced | Mean wall minus client pacing |
|---|---:|---:|---:|---:|---:|
| direct-gemini | 20 | 0 | 4,575 | 4.66 s | 1.16 s |
| fixed-workflow | 37 | 0 | 70,753 | 9.31 s | 2.26 s |
| course-agent | 76 | 10 | 238,453 | 19.11 s | 5.64 s |

Token totals include only calls with usage returned: 20/20 direct, 36/37 fixed, and 71/76 agent. Failed requests may not report token usage. Wall-minus-client-wait is an operational approximation, not a controlled model inference-speed benchmark.

## Evidence measurements

17 of the 20 completed questions have annotated gold course pages. Using explicitly named basename/alias page matching:

| System | Initial evidence hit | Accumulated evidence hit | Cited-page hit |
|---|---:|---:|---:|
| fixed-workflow | 10/17 | 10/17 | 2/17 |
| course-agent | 4/17 | 6/17 | 2/17 |

The agent recovered an annotated page after an actual first-search miss in **2/10 opportunities**. Its accumulated evidence hit was nevertheless lower overall than the fixed workflow (6/17 versus 10/17). Cited-page hits were unchanged (2/17 each). Alternative course pages can also be valid support, so these are location metrics, not unsupported-claim rates.

## Limits and next engineering priorities

This is a small, stopped pilot, with partial topic balance: {"1": 3, "2": 3, "3": 3, "4": 3, "5": 3, "6": 3, "7": 2}. Its Wilson 95% accuracy intervals are wide: direct 76.4–99.1%, fixed 11.2–46.9%, agent 25.8–65.8%. It supports a preliminary observed gain over the fixed workflow, not a general superiority claim.

The main current bottlenecks are brittle submission formatting, insufficient source coverage, and extra exposure to service failures. The next engineering step should make citation rendering deterministic from validated structured IDs and improve feedback/tool availability presentation, while retaining source-ID checks and semantic review. Rerun development checks and then a separate held-out set. Do not weaken evidence requirements merely to raise MCQ coverage.

Claim support/prohibited-claim rates have not been human-rated. Reviewer approval is not independent factuality validation. The saved blinded rating sheets are available for follow-up.

## Complete attempt accounting

The earlier unpaced full-bank service-failure run is retained separately: 501 completed records, 494 service errors (491 HTTP 429 and 3 HTTP 503), 6 answered and 1 abstained. Its all-item correct counts were direct 3/167, fixed 2/167, agent 1/167. Those availability-dominated numbers are not pooled with this paced pilot or hidden.

All development smoke files, model-access and quota diagnostics, frozen manifests, raw traces and source hashes are retained. During development, the agent wire schema and safe feedback were fixed before this pilot. No runtime source changed after the paced pilot freeze. One offline reporting-only correction renamed selected tool actions as attempts and separately counted successful tool observations; its hashes are recorded in analysis-provenance.json.

Offline checks: **121 passed, 1 skipped**. The skip protects the user’s existing local credential file. New implementation/evaluation files remain local and uncommitted; no additional push or deployment was performed.

Files: `halted-analysis.json`, `halt-status.json`, `manifest.json`, `runs.jsonl`, `matched-completed-bank.json`, `zia-metrics/`, and `evidence-and-rating/`.
