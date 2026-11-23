# Revised course agent: course12 comparison

For the current Gemini/MiniMax evaluation pair, limits and dataset queue, see
[the final-project testing plan](FINAL_PROJECT_TESTING_PLAN.md). The results below
remain the historical Gemini/Super comparison.

This branch extends Gia's `gia/eval-mixed-path-and-routing` at `5c026bd`, preserving her
routing/mixed-path scoring, OpenAI-compatible adapter, offline floor and diagnostic files.
It adds deterministic submission rendering, explicit reviewer states, rate-limited provider
adapters, an open-ended dataset runner and the two-provider course12 results.

## Read the results

[Comparison report](../../results/dataset-runs/2026-11-22-course12/report.md)
and [machine-readable metrics](../../results/dataset-runs/2026-11-22-course12/summary.json).
The [complete answer pairs](../../results/dataset-runs/2026-11-22-course12/answers.md)
show both providers beside each question. The
[combined blinded sheet](../../results/dataset-runs/2026-11-22-course12/ratings-combined/rating_sheet.csv)
pools all 24 answers; keep its separate rating key away from the assessor.

Both providers returned answers for 12/12 cases with zero abstentions, terminal errors,
submission-validation failures or reviewer rejections. Gemini used 40 logical calls / 41
requests (one HTTP 503 recovered); NVIDIA used 37 calls / 37 requests. Neither recorded HTTP
429 or a local quota block. The client admission audit measured at most 10 requests/minute
and 37,608 recorded tokens/minute for Gemini, and 3 requests/minute and 12,698 recorded
tokens/minute for NVIDIA, within their configured ceilings. See the run's `audit.json`.

Each `gemini35/` and `nvidia-super/` result folder includes:

- `runs.jsonl`: all question outcomes, complete answers, evidence and raw agent/reviewer traces.
- `invocations.jsonl`: start/end journal for each logical model call, including retries and usage.
- `settings.json`, `completion.json` and admission snapshots: effective controls and accounting.
- `ratings/rating_sheet.csv` and `rating_key.csv`: blinded independent assessment materials.

The model IDs are `gemini-3.5-flash-lite` and
`nvidia/nemotron-3.5-super-vl-120b-a12b`. Questions are the 12 open-ended course cases
`coe001`–`coe012` from `data/evaluation/csci566_pilot_v1/course_openended_v2.json`.
Both use the same 3,179-passage course corpus and revised full agent. Web is disabled;
this archived run also disabled the calculator. New course-only runs enable the
local calculator independently of web access.

Answer delivery, abstention, errors, reviewer/format failures, requests and resource use are
measured automatically. Answer-unit coverage and unsupported/prohibited claims remain
**unrated** until independent blinded/manual assessment. The agent's own reviewer approval
is not an independent correctness score. Gold answers and rubric fields are used only offline.

## What changed

The model submits ordered `claims` with `text` and collected `evidence_ids`, plus an optional
MCQ `choice`. Code validates IDs, deduplicates references and renders the complete answer and
inline citations. The reviewer keeps request-coverage, support and authority checks, accepts
`contradiction_status=none_found` or `resolved`, and rejects `unresolved` or blocking issues.
Optional suggestions do not block an otherwise complete answer. Citation-like markers authored
inside claim text are rejected; mathematical intervals and technical tokens remain content.

Gemini and NVIDIA preserve process-shared admission, bounded retry/cooldown and token controls.
The experiment used the previously existing shared limiter state, including earlier requests;
creating this branch/worktree did not reset account counters. Limits are local configured
ceilings, not a claim about every account's allowances. Each worker stops on terminal service,
authentication, billing or exhausted-quota failures and preserves designated/missing outcomes.

Gia's `--policy-format-example` remains accepted, with a structured-protocol example. Her
scripted offline stand-in now emits the revised schema and retains its explicit mock identity.
Archived floor numbers remain historical records, not real model performance.

## Reproduce

Use Python 3.11+ and the pinned backend environment (`cd backend && uv sync --group dev`).
Keep keys in `backend/.env` or exported environment variables. All local checkouts sharing
an account should use the same `API_RATE_LIMIT_DIR`; preserve its existing contents.

To inspect/report the saved run without model requests:

```bash
python eval/course_dataset_run.py --out results/dataset-runs/2026-11-22-course12 --report
```

The SQLite file is ignored by Git. Rebuild it exactly from the already-tracked snapshot:

```bash
python eval/course_dataset_run.py --out results/dataset-runs/2026-11-22-course12 --rebuild-corpus
```

The command checks the snapshot and reconstructed passage-content hashes. The result manifest
also records dataset/public-input hashes and runtime-source hashes. `runtime-source.tar.gz`
contains the exact code used for this run, without credentials or local quota state.

For an intentional **new** experiment, select a new output directory:

```bash
python eval/course_dataset_run.py --out results/dataset-runs/course12-repeat \
  --prepare --db results/dataset-runs/2026-11-22-course12/corpus.db
python eval/course_dataset_run.py --out results/dataset-runs/course12-repeat --model-key gemini35
python eval/course_dataset_run.py --out results/dataset-runs/course12-repeat --model-key nvidia-minimax-flash
python eval/course_dataset_run.py --out results/dataset-runs/course12-repeat --report
```

Resume with `--resume` only to finish missing outcomes under identical hashes/settings.
Saved errors and abstentions are not retried. Model IDs are explicit; no provider/model fallback
or extra dataset is started automatically. Report API time and client waits separately.
