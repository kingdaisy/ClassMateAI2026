# Final-project testing plan — November 22, 2026

Status: configuration ready; no new inference started. Start each dataset manually
when requested. This plan supersedes the three-model compact NVIDIA pilot.

## Active pair and account controls

| Runner key | Exact model | Provider | RPM | TPM | Rolling 24h requests |
|---|---|---|---:|---:|---:|
| `gemini35` | `gemini-3.5-flash-lite` | Gemini | 10 | 250,000 | 1,000 |
| `nvidia-minimax-flash` | `minimaxai/minimax-m3.1-flash` | NVIDIA | 35 | 64,000 | 1,000 |

These are local ceilings, not verified contractual provider quotas. Gemini retains
the previously exercised limits. MiniMax retains the user's 35-RPM setting. Its local TPM ceiling was raised from
16,000 to 32,000, then to 64,000 at the user's request after the pilot showed substantial client
waits. This is a trial increase, not a verified NVIDIA token allowance; one
recovered provider 429 occurred even at 16,000 TPM. NVIDIA's model API reference
does not establish this account's hosted TPM quota:
https://docs.api.nvidia.com/nim/reference/minimaxai-minimax-m3-1-flash
Validate 64,000 TPM on the next manually triggered course12 run before the larger
queue. If recurrent 429s occur, stop, preserve outcomes and reduce the ceiling
before a new experiment; do not silently change frozen limits or erase counters. Smooth pacing,
one in-flight request per provider, shared 429 cooldown and bounded retries remain
enabled. Daily token ceilings remain disabled (`TPD=0`); TPM/RPD still apply.

The active ignored `backend/.env` contains only these two model/API configurations
and pins `API_RATE_LIMIT_DIR` to the existing shared directory in the original
checkout. It has mode 0600. No shared usage history or old results were reset.
The original checkout's credential file remains unchanged. Historical adapters
remain available for compatibility, but the dataset runner offers only this pair;
the NVIDIA adapter's default is now MiniMax. No automatic model fallback.

Both models use identical reasoning/evidence budgets: 12 actions, 16 logical calls,
3 submissions, 60-second transport timeout, at most 3 transport attempts per call,
4,096 initial output tokens with the existing 8,192 retry ceiling, 300-second call
wall budget including pacing, and 3,600-second question budget. Keep existing
context limits and submission/reviewer logic unchanged. Provider pacing differs;
report API latency and client waits separately. Do not normalize the Bolt reviewer
`blocking_issues: ["false"]` failure silently during this comparison.

## Dataset queue

Run a separate saved experiment for each row, with both models on the same questions
and tool profile. All counts below were read from the current files.

| Order | Dataset | Cases/model | Purpose / readiness |
|---:|---|---:|---|
| 1 | `data/evaluation/csci566_pilot_v1/course_openended_v2.json` | 12 | Course-only gate; fresh pair and blinded rubric grading before the larger runs |
| 2 | `eval/permuted_bank.json` | 167 | Main MCQ practice benchmark; use fixed option permutations |
| 3 | `eval/midterm.json` | 56 | Separate held-out-style exam; report which cases have automatic answer keys |
| 4 | `data/evaluation/csci566_pilot_v1/benchmark.json` | 40 | Draft mixed/routing set: 38 course, 2 web; needs a separate web-enabled freeze |
| 5 | `data/evaluation/csci566_pilot_v1/web_search_openended_v1.json` | 8 | Draft web-search set; needs web-enabled freeze and verified search credentials |
| 6 | `data/evaluation/course_path_dev_v1/questions.jsonl` | 18 | Development diagnostic; join separate answer keys offline; do not label held-out |
| 7 | `eval/extra_out_of_slides.json` | 15 | Draft out-of-slide diagnostic; verify evidence/labels first |

Total queue: 316 designated cases per model, 632 outcomes. Do not pool these into
one headline accuracy: the datasets serve different purposes and may overlap.
`eval/bank.json` is the unpermuted version of the 167-case bank, not another test set.
`course_compact4_v1.json` is a subset of course12, not an additional benchmark.

Course-only uses the frozen 3,179-passage corpus with the local calculator enabled
and web access disabled. Do not use that profile to claim web-search or mixed-path
performance. Before rows 4–5, configure
and verify the same web-enabled profile for both models, validate source/evidence
access, and archive it as a separate experiment. Web search credentials are not
present in the new two-model environment. No course-only substitution or fallback.

All draft packs need label/evidence review; validate answer-key availability before
claiming automatic correctness. Keep the 18-case development pack visibly separate.

## Manual execution and freeze

Use the installed backend Python environment and export `PYTHONPATH` for this
checkout. Pass `--env-file backend/.env` to every prepare/live command; avoid stale
exported model/limit variables because environment loading does not override them.
Use a new output directory after any source/config change. Old runs remain valid
historical artifacts with their own archived sources; do not resume them with the
new runtime hashes.

For course12, from the repository root, with `python` pointing to the backend venv:

```bash
python eval/course_dataset_run.py --out results/dataset-runs/final-course12-pair-v1 \
  --env-file backend/.env --prepare \
  --dataset data/evaluation/csci566_pilot_v1/course_openended_v2.json \
  --models gemini35 nvidia-minimax-flash \
  --db results/dataset-runs/2026-11-22-course12/corpus.db
python eval/course_dataset_run.py --out results/dataset-runs/final-course12-pair-v1 \
  --env-file backend/.env --model-key gemini35
python eval/course_dataset_run.py --out results/dataset-runs/final-course12-pair-v1 \
  --env-file backend/.env --model-key nvidia-minimax-flash
python eval/course_dataset_run.py --out results/dataset-runs/final-course12-pair-v1 --report
```

Preparation sends no inference. Inspect the frozen manifest for exact model IDs,
limits, shared admission path, source/data/corpus hashes and tool profile before
execution. Run one model at a time and one dataset at a time; alternate first-model
order across datasets and record it. Resume only missing questions with unchanged
hashes/settings. Preserve saved errors and abstentions. Stop on terminal service,
authentication, billing or exhausted-quota errors; recovered retries stay recorded.
Do not erase quota counters or immediately restart failed cases as successes.

## Outputs and grading

Save every designated outcome, raw trace, invocation journal, effective settings,
completion/missing IDs, admission snapshots and source archive. Audit actual rolling
requests/tokens against local caps. Report answer coverage, abstentions, overall
correctness, answered-only correctness, API errors, submission/schema/reviewer
failures, calls/requests, reported tokens, API latency, client waits and total wall
time. Failed calls can omit token usage: disclose incomplete token accounting.

MCQ correctness uses fixed keys offline and designated denominators. Open-ended
correctness requires blinded assessment against answer units/prohibited claims;
the agent's reviewer acceptance is only delivery validation. Keep gold answers,
rubrics and rating keys out of runtime prompts. Historical GPT-4o-mini and Super
results remain secondary references, labeled with different run conditions.

After the fresh course12 pair completes, inspect failures and grade it before
starting row 2. If runtime behavior must change, freeze a new version and rerun both
models rather than mixing configurations. Commit/publish this follow-up only when
requested; this configuration update does not launch jobs or push to remote.
