# Live Gemini comparison — November 14, 2026

This document accompanies the live results under
`results/live-agent-comparison-2026-11-14/`. Scores will be filled from the completed
pilot; no partial result is treated as a final answer-quality estimate.

## User-approved configuration

- Use `gemini-3.5-flash-lite` throughout; do not switch to 3.8.
- Make no new OpenAI calls. Zia's documented GPT-4o-mini result, 133/167 (79.6%),
  is a historical full-bank reference, not a matched score on this pilot.
- After discovering a 15-request/minute free-tier limit, the user selected a balanced
  30-question pilot instead of another full 167-question comparison.
- The private key is loaded from ignored `backend/.env`; no credential values are
  written to reports, traces, manifests or source code.

## Development and operational findings

The saved key passed a real model-access probe. Direct Gemini and the fixed graph
were callable. The original agent's union of differently shaped argument objects
was rejected by the live Gemini API. Its wire schema was flattened to nullable named
argument fields; strict per-tool/submission validators still check selected arguments.
The live action errors also exposed overly generic validation feedback. The controller
now reports field paths and validation error types without reflecting input values.
Model service failures now retain numeric HTTP status and safe transport-attempt metadata.
These are development-stage fixes, made before the paced pilot was frozen, with no
question-specific rules or gold answers supplied to the runtime.

All development smoke attempts remain saved. Some fixed-workflow and agent runs failed
citation formatting or exhausted submission attempts. Such behavior is a measured
failure mode, not grounds for silently replacing a scored answer or tuning during the pilot.
The semantic reviewer remains a separate call to the same model, not an independent
factuality oracle. Claim support has not been independently human-rated.

## First full-bank run: service failure experiment

The initial three-worker attempt completed 501 records (167 questions × 3 conditions),
but 494 ended in service errors: 491 HTTP 429 and 3 HTTP 503. It produced only 6 answered
records and 1 abstention. The three conditions' all-item correct counts were 3/167 direct,
2/167 fixed workflow, and 1/167 agent. These are availability-dominated outcomes; they
cannot establish comparative answer quality. All attempts remain in
`gemini35-bank167/runs.jsonl` and `service-failure-summary.json`.

A diagnostic confirmed `GenerateRequestsPerMinutePerProjectPerModel-FreeTier`, quota 15,
with a retry delay around 51 seconds. The first runner submitted the full queue before
this was diagnosed; it should have stopped sooner. The paced runner now uses a shared
five-second minimum between request starts (at most about 12/minute), one worker, and a
circuit breaker after three consecutive terminal 429/503 outcomes. No failed first-run
record is replaced by a later pilot answer.

## Pilot protocol

Source bank: Zia's `eval/permuted_bank.json` (167 MCQs). Sampling uses topic ID prefixes
only, seed 20261114, shuffling within each group and selecting round robin. Topic counts
are 5, 5, 4, 4, 4, 4, 4. Neither answers, evidence labels nor earlier correctness outcomes
influence selection. `selected-bank.json` retains offline labels; the worker receives
only the question and options.

Conditions: direct Gemini; the existing fixed SQLite retrieve–assess–answer/abstain graph;
and the course-only tool agent. They use the same rendered question/options, model,
temperature 0, 4,096 output-token ceiling and one service attempt. Both retrieval conditions
use the same 3,179-passage SQLite snapshot. No web or calculator is enabled in this ablation.
The agent's larger investigation/reviewer budget is explicit in the frozen manifest.
The direct prompt uses structured JSON and an explanation; it differs from Zia's short
`cb-v1` prompt, so it is not an exact historical reproduction.

Results are flushed per item. Overall accuracy includes errors and abstentions; answered-only
accuracy is supplementary. Citation/page hits measure annotated source locations, not claim
entailment. Evidence recovery means a later collected page matches gold after the agent's
actual first course search missed; it does not by itself establish answer correctness.

Client pacing is recorded separately from transport latency. Reported wall time includes
client waits; wall-minus-client-wait and API transport time are additional operational
measurements, not controlled server inference benchmarks.

## Reproduce

From the implementation checkout, with the private key already saved:

```bash
backend/.venv/bin/python eval/live_mcq_comparison.py --out results/new-pilot --sample-size 30
backend/.venv/bin/python eval/live_mcq_comparison.py --out results/new-pilot --sample-size 30 --run
backend/.venv/bin/python eval/report_live_mcq.py results/new-pilot
backend/.venv/bin/python eval/grade.py results/new-pilot/selected-bank.json results/new-pilot/runs.jsonl results/new-pilot/zia-metrics
backend/.venv/bin/python eval/grade_agent.py results/new-pilot/selected-bank.json results/new-pilot/runs.jsonl results/new-pilot/evidence-and-rating
```

Use a new directory for any repeat; never overwrite a completed comparison. The original
graders' metric definitions are retained. The added analysis reports all designated items,
missing/error/abstention counts, paired outcomes, source-page hits, calls, reported tokens,
and client pacing separately. Human claim-support ratings remain unfilled.

## Halted result

The user halted the run after 20 matched questions per system. Direct Gemini: 19/20 (95%); fixed workflow: 5/20 (25%); course agent: 9/20 (45%). Full breakdown: `results/live-agent-comparison-2026-11-14/gemini35-pilot30-paced/REPORT.md`. No further live requests are running.
