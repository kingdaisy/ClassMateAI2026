# ClassMateAI evaluation checkpoint — November 14, 2026

**State: stopped at the user's requested boundary of 56 unique agent outcomes.**
No evaluation API process is running. There are 111 question IDs without a completed
paced-agent outcome. The separate billing-retry queue is paused and has not run.

## What this commit publishes

This is a **documentation and evaluation-records checkpoint only** on
`feat/tool-agent-2026-11-14`, after implementation commit `fe67a59`.
It includes reports, raw traces, manifests, diagnostics, test-result logs, rating sheets,
and checkpoint metadata. It deliberately includes **no new executable source or tests**.

The live experiments used local Gemini action-schema compatibility fixes, more specific
validation feedback, and evaluation/resume/limiting runners. Those implementation and test
changes remain uncommitted locally, as requested. Their paths and hashes are listed in
`CHECKPOINT_2026-11-14.json`. Consequently, the online code at `fe67a59` alone does not
reproduce the live evaluated runtime; this checkpoint preserves the evidence rather than
publishing that runtime. No API credentials or private `.env` files are included.

## Results at 56

| Metric | Count | Percentage |
|---|---:|---:|
| Overall MCQ accuracy | 23/56 | 41.07% |
| Correct among returned answers only | 23/24 | 95.83% |
| Answer coverage | 24/56 | 42.86% |
| Abstentions | 5/56 | 8.93% |
| Errors | 27/56 | 48.21% |
| Wrong returned answers | 1/56 | 1.79% |

Overall accuracy checks the chosen MCQ option against its gold answer and includes errors
and abstentions in the denominator. The 95.83% is the agent's answered-only accuracy;
it excludes its 27 errors and 5 abstentions and must not be presented alone as full-test accuracy.

The 27 errors have these mutually exclusive primary causes:

| Primary cause | Questions |
|---|---:|
| Submission validation exhausted | 10 |
| Billing/account block, HTTP 402 | 9 |
| Temporary service failure, HTTP 503 | 7 |
| Interrupted while the billing-blocked run was stopped | 1 |

Some service-failed questions also had earlier formatting failures. HTTP response totals
are not distinct question counts: ten HTTP 402 responses affected nine questions, and
eight HTTP 503 responses included seven failed questions plus one recovered case.
The last interruption is labeled `interrupted_by_user` in the raw trace, but it was caused
by stopping the queue when billing was blocked; it was not a factual answer error.

Submission failures included missing/empty citation lists, inline markers disagreeing
with structured IDs, and claim text failing the current verbatim-match requirement.
These errors do not by themselves prove the proposed answer was factually wrong.

## Evidence coverage is a separate metric

48 completed questions have annotated gold course pages. Accumulated evidence hit is
21/48 (43.75%); cited-page hit is 7/48 (14.58%). Mean cited-gold-page recall across eligible
questions is 10.42%; micro recall is 7/84 annotated page labels (8.33%). These denominators
include unanswered and error cases. Alternative course pages can also be valid support.

For example, if gold pages are P1/P3/P5 and a correct option cites P1/P3, MCQ credit is 1,
any-page citation hit is 1, and page recall is 2/3. MCQ correctness does not independently
penalize omitted required facts. Required-answer-unit completeness and unsupported-claim
rates have not been independently human-rated. Runtime reviewer approval is not independent
semantic validation.

## Comparisons and provenance

- The original matched 20-question pilot: direct Gemini **19/20 (95%)**; fixed workflow
  **5/20 (25%)**; course agent **9/20 (45%)**.
- Zia's historical GPT-4o-mini closed-book result: **133/167 (79.64%)**, documented on
  `origin/eval` at `6aa72ed`; not rerun here. Raw historical per-question records were unavailable.
- These reference scores are not matched comparisons against the current 56-question subset.
- All live comparison conditions used `gemini-3.5-flash-lite`. No new OpenAI calls were made.
- The first 20 agent outcomes came from the three-system pilot; 36 more came from the
  agent-only continuation. Raw and derived views overlap and must not be concatenated as
  independent attempts.
- The earlier unpaced full-bank run is retained separately: 501 records, of which 494
  ended in service errors. It is an availability-failure experiment, not a clean quality comparison.

## Operational changes and current limits

The original action argument union was rejected by Gemini; the local wire schema was flattened
while retaining strict per-tool validation. Local feedback now reports safe field/type errors.
A serial runner checkpoints questions and calls and prevents duplicate completed IDs.

The observed project quota was 15 requests/minute. Initial pacing used five seconds between
request starts. Continuation uses **one worker, at least ten seconds between starts, and at most
six model invocation attempts per new question including review**, with SDK/service retries off.
There are cooldowns for 429/503 and immediate queue stops for permanent account/configuration
errors. The first 20 questions had a 16-call ceiling; subsequent questions had six. The aggregate
therefore has mixed resource-budget cohorts.

The user accidentally enabled paid billing without adding prepaid funds. HTTP 402 represented
a zero prepaid balance, not evidence that these tests spent prepaid credits. After disabling
project billing, the small access recheck succeeded and the run resumed. No new 429 or 402 was
observed in completed continuation records after restoration; temporary 503s still occurred.

SQLite file headers changed during normal corpus opens. A logical data hash verified that all
3,179 passage texts and provenance fields still match the original compressed corpus snapshot.
That verification and the transport-only resume changes are recorded alongside the results.

The user authorized separate reattempts of the ten billing-affected/interrupted questions after
the first pass. The journal showed nonuniform earlier call counts: one already consumed six
and gets no further request; one has four calls left; eight have five calls left. Original failures
must remain preserved and retries must not use best-of answer selection. This retry stage is
currently paused by the subsequent user-requested stop at 56.

## Next continuation, only when requested

1. Keep the current agent/model/corpus and completed outcomes identifiable by saved hashes.
2. Resume only uncompleted IDs with one worker and the existing request/call limits.
3. Keep billing retries separate, within each question's remaining allowance, and preserve originals.
4. Report both first-pass and explicitly labeled post-billing views if retries are later completed.
5. Evaluate citation rendering/claim matching as engineering follow-up without weakening evidence checks.
6. Use independent rubric review for completeness/support; do not equate page hits or reviewer approval
   with semantic correctness.

No further API execution is scheduled by this checkpoint.

## Key saved records

- `results/agent-full167-steady-2026-11-14/SNAPSHOT56.md`
- `results/agent-full167-steady-2026-11-14/snapshot56-analysis.json`
- `results/agent-full167-steady-2026-11-14/snapshot56-error-breakdown.json`
- `results/agent-full167-steady-2026-11-14/snapshot56-runs.jsonl`
- `results/agent-full167-steady-2026-11-14/snapshot56-evidence-metrics/`
- `results/agent-full167-steady-2026-11-14/invocation-journal.jsonl`
- `results/agent-full167-steady-2026-11-14/manifest.json`
- `results/live-agent-comparison-2026-11-14/gemini35-pilot30-paced/`
- `results/live-agent-comparison-2026-11-14/gemini35-bank167/service-failure-summary.json`

The last broad offline suite recorded 125 passed and 1 skipped; later focused transport,
resume-fingerprint, and billing-retry integration checks also passed. Saved logs identify
which checks ran at each development stage; no model-quality claims come from mocked tests.
