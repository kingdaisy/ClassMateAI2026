# ClassMateAI tool agent: implementation and measured evaluation

Updated November 22, 2026. The revised agent and provider controls are described below.
The current course12 live comparison, raw answers, settings and reproduction instructions
are in [COURSE12.md](COURSE12.md). Independent semantic answer quality remains unrated.
Historical November 14 configuration checks and experiments are retained in the later sections.

## What runs

`backend/course_workflow/agent.py` implements one action–observation loop. A structured model
selects tools and arguments, maintains a question-parts checklist, observes results and rejection
feedback, and chooses its next action. There is no mandatory search or recovery sequence.
The unchanged fixed graph in `workflow.py` remains selectable as `--system baseline`.

Tools are `search_course`, `read_course` with up to two neighbors on each side, `search_web`,
`read_web`, and `calculate`. Course search extends Zia's existing `CorpusDBRetriever`; it does
not introduce another retriever. Document filenames serve as document IDs and titles in context.
Full page reads reassemble all indexed text chunks by character offsets. They do not perform
vision, and cannot supply content absent from text extraction. Oversized pages are explicitly
marked truncated and cease to be labeled complete.

The web integration uses a configurable Tavily key and its actual search endpoint, following
[the service API reference](https://docs.tavily.com/documentation/api-reference/endpoint/search).
Search results provide discovery URLs and snippets only; they never become citable evidence.
`read_web` accepts a previously discovered URL and fetches the HTML/text body. It preserves the
requested/final URL, fetch time and body hash, rechecks public HTTPS redirects, caps transfer at
1 MB, and rejects unsupported content types. PDF/JavaScript-only websites are not handled.
Calculation parses a small numeric AST, bounds operations/magnitude/exponents, and never
executes unrestricted Python, functions, imports or shell commands.

Only validated actual tool outputs enter the per-question evidence registry. The original
question is always retained. Tools and controller do not import answer keys or grading rubrics.
The runtime input adapter allowlists question text and option text, stripping correctness labels.

`submit_answer` takes structured claims (`text`, `evidence_ids`) and an MCQ `choice` when options
are supplied. Code validates collected IDs, deduplicates references, and renders all claim text,
the answer prefix and inline citations. The model no longer maintains duplicate answer text and
citation lists. A separate bounded
semantic reviewer checks the complete original request, claim support, uncertainty, contradictions,
and course authority. It receives cited and other collected evidence, never gold answers. Rejection
becomes feedback; the model may revise, investigate or abstain. This is a fallible model check,
not a guarantee of factuality or a substitute for independent evaluation.

The reviewer records `contradiction_status` as `none_found`, `resolved`, or `unresolved`, including
material uncertainties. The first two can pass; unresolved issues, missing support/coverage,
authority violations, and explicit blocking issues cannot. Optional suggestions do not block an
otherwise complete answer. Malformed reviewer output is recorded separately from submission
validation. API failures remain errors with their transport history.

The current November 22 course12 comparison and controls are saved in
`results/dataset-runs/2026-11-22-course12/`. Its runner preserves three transport attempts per
logical call, the original shared admission directory and provider-wide pacing. Source hashes,
dataset inputs and corpus identity are frozen before the run. Interruption/deadline paths retain
partial model-call history instead of dropping previously consumed requests from the totals.

Defaults: 12 decision turns, 16 logical model calls including review, 3 submissions, 180 seconds
per question, 30 seconds per operation, 16,000 characters per source, 64,000 total evidence
characters, 110,000 serialized context characters and 16,000 model-output characters. The runner
historically used one service attempt, temperature 0 and 4,096 output tokens for both systems.
The current course12 runner uses the explicit settings in its manifest and at most three attempts.
Each agent
search returns at most 8 passages. A larger total agent investigation budget is explicit, not a
matched-cost experiment. Deadline control requires a POSIX main thread; use the provided CLI or
runner. The current FastAPI/frontend path remains the baseline; an agent HTTP integration is not
part of this change. Budget exhaustion and persistence failure return errors, never success.

## Historical November 14 tests and configuration checks

The final saved test result is in `results/agent-2026-11-14/tests.txt`. The full backend and corpus
suite passes. Covered paths include distinct tool orders, direct abstention, empty-search recovery,
multiple sources, neighbor reads, reviewer rejection and revision, invalid citations, calculator
restrictions, real HTTP client response parsing with mocked transports, web failures/redirects/
transfer limits, budgets/deadlines, logging, SQLite page reconstruction and corpus isolation,
mixed citations, structured choices, and keeping missing/errors/abstentions in metric denominators.
Scripted models establish controller behavior only. The first run had one missing `python-pptx`
test dependency; that dependency is now pinned and the complete suite was rerun successfully.

Historical setup checks on November 14 found no `GEMINI_API_KEY` or `TAVILY_API_KEY`. The original
checkout's backend `.env` has a `gemini-3.5-flash-lite` setting but no model key; it was read only
for configuration checks and not copied. The implementation's inherited default model ID is
`gemini-3.8-flash`, recorded in that historical manifest. The current provider defaults and
explicit course12 models are Gemini 3.5 Flash Lite and NVIDIA Super; see COURSE12.md.

There were eight live-intended smoke invocations across implementation reruns: six invocations
of the development question (three baseline/agent pairs), plus pilot question `a001` under each
evaluation-runner mode. All eight returned explicit `configuration_error`; each recorded one
logical model-call attempt, and no model service call was made. The pilot runner smoke is
separate from the frozen comparison and must not be hidden. Two earlier development outcomes
are reconstructed from retained task tool output because their initial raw traces were overwritten;
their earlier exact source hashes are unavailable. Later reruns retain prior manifests/traces in
`history/`. This limitation affects configuration checks only, with no quality scores involved.
The manifest and `attempt-accounting.json` record these attempts. Full comparison attempts:
0/40 pilot, 0/12 course, 0/8 web per system. This is blocked evaluation, not zero accuracy.

A direct source-reader integration smoke successfully fetched the Python AST documentation,
producing 72,243 readable characters with URL, timestamp and SHA-256 saved in
`web-read-smoke.json`. This verifies network reading only; it is not a web-search/agent-quality run.
Actual Tavily searching remains untested live without its key.

## Measured results

Corpus: current `main` slide PDFs plus the checkout's existing notes/syllabus, 13 documents and
3,179 text-extracted passages. Both systems use the same snapshot. No OCR or vision was run.
The compressed corpus export, material/source hashes, database hash, dataset hashes and settings
are saved alongside the results. The extraction completed; pypdf emitted repaired-object warnings.

| Separate evaluation | Denominator | Measured result |
|---|---:|---:|
| 40-question pilot, initial lexical retrieval, alias hit@8 | 35 with gold course pages; all 40 attempted | 27/35 = 77.14% |
| 12 course questions, initial lexical retrieval, alias hit@8 | 12/12 attempted | 12/12 = 100% |
| 12 course questions, mean annotated-page recall@8 | 12/12 attempted | 95.83% |
| 8 web questions, course retrieval | 8/8 attempted, zero gold course-page labels | Not applicable |
| Separate 167-item bank: stem-only hit@8 | 151 retrieval-eligible | 80/151 = 52.98% |
| Same bank: stem plus options hit@8 | Same 151 | 86/151 = 56.95% |

The separate bank's query-form difference is **+6/151, +3.97 percentage points**. It is a lexical
query comparison, not an agent gain. Mean reciprocal rank changes from 0.3771 to 0.4001
(+0.0230). Zia's retrieval-only evaluator and metric definitions were reused unchanged.
For the draft sets, explicitly named **alias** metrics normalize basenames/case and ` (1)` only;
no editions/pages are remapped. All 35 pilot and all 12 course questions with gold course labels
have their annotated pages in the index. Page availability/hit does not establish sufficiency.

An offline literal-snippet audit finds normalized text matches for 35/35 pilot annotations and
1/17 course-v2 annotations. The course-v2 annotations commonly paraphrase slides: inspected
examples on gradient clipping and frozen-base backprop express the slide content in different
wording. A nonmatch is not proof of an incorrect label. Validate the draft rubrics and page
sufficiency with the team before treating this as a finalized benchmark.

| Baseline versus agent quality/resource metric | Baseline | Agent | Delta |
|---|---|---|---|
| MCQ accuracy | Unavailable | Unavailable | Unavailable |
| Required-answer-unit coverage | Unrated | Unrated | Unavailable |
| Unsupported/prohibited claims | Unrated | Unrated | Unavailable |
| Final-answer citation support/coverage | Unavailable | Unavailable | Unavailable |
| Answer coverage, abstention and error rates on comparison sets | Not run | Not run | Unavailable |
| Live latency, token use and tool/model calls | Not measured | Not measured | Unavailable |
| Evidence recovery after initial failure | Not measured | Not measured | Unavailable |

No quality metric has a measured improvement, regression or equality. Eight configuration failures
and the direct web-body fetch are reported as engineering checks, not as quality/resource estimates
for completed answers. Raw smoke timings are retained but have no model-latency interpretation.

## Reproduce

Run from the implementation checkout. No credentials should be committed or echoed.

```bash
uv sync --project backend --group dev
PYTHONPATH=.:backend backend/.venv/bin/python -m pytest backend/tests corpus/tests -q
backend/.venv/bin/python -m corpus ingest --db results/rebuilt/corpus.db --corpus csci566 materials
```

Alternatively import the exact saved corpus after decompressing `corpus-snapshot.jsonl.gz`:

```bash
gzip -dk results/agent-2026-11-14/corpus-snapshot.jsonl.gz
backend/.venv/bin/python -m corpus import-jsonl --db results/rebuilt/corpus.db results/agent-2026-11-14/corpus-snapshot.jsonl
```

Set `GEMINI_API_KEY`, `TAVILY_API_KEY`, and `GEMINI_MODEL` locally or in `backend/.env`.
Use a new result directory to preserve this run. This command performs a development smoke,
saves frozen configuration/hashes if it passes, and runs paired baseline/agent evaluations on
all three separate datasets. Missing web credentials block the web set explicitly.

```bash
backend/.venv/bin/python eval/compare_agent.py --db results/rebuilt/corpus.db --out results/live-comparison
```

Individual runs and offline draft grading:

```bash
backend/.venv/bin/python eval/run_system.py data/evaluation/csci566_pilot_v1/benchmark.json results/baseline.jsonl --system baseline --condition baseline --db results/rebuilt/corpus.db
backend/.venv/bin/python eval/run_system.py data/evaluation/csci566_pilot_v1/benchmark.json results/agent.jsonl --system agent --condition agent --db results/rebuilt/corpus.db
backend/.venv/bin/python eval/grade_agent.py data/evaluation/csci566_pilot_v1/benchmark.json results/agent.jsonl results/agent-grade
PYTHONPATH=.:backend backend/.venv/bin/python -m course_workflow.agent_cli 'Explain gradient clipping and calculate 3*4.' --db results/rebuilt/corpus.db
```

Repeat the individual commands with `course_openended_v2.json` and `web_search_openended_v1.json`;
keep their result files separate. `--course-only` disables web/calculation for the first increment.
Do not interpret baseline inability to access web as evidence of adaptive-investigation gains.
For a course-agent ablation, compare baseline to `--system agent --course-only`; compare the full
agent separately to isolate web/calculation capability.

Offline retrieval and annotation checks:

```bash
backend/.venv/bin/python eval/retrieval_drafts.py --db results/rebuilt/corpus.db --out results/retrieval-drafts.json
backend/.venv/bin/python run_retrieval.py eval/permuted_bank.json --db results/rebuilt/corpus.db --corpus-id csci566 --out results/retrieval-bank167
backend/.venv/bin/python eval/audit_gold.py --db results/rebuilt/corpus.db --out results/gold-evidence-audit.json
```

`grade_agent.py` produces all-designated-item MCQ accuracy, answer/abstention/error counts,
initial/accumulated/cited evidence alias hits, page coverage, actual-initial-miss recovery,
latency/model/tool totals, and shuffled human-rating sheets with a separate condition key.
Missing records count as errors; duplicate question/condition records are rejected. Its extra
metrics do not overwrite the original graders' definitions. Required-answer-unit and prohibited/
unsupported-claim ratings remain blank/null until independent human review; no automated rubric
judge is presented as semantic truth. Original trace fields remain available to Zia's adapters,
including `model_calls` as a list, course citation locations and `timings_ms.total`. The adapter
retains course citations for mixed provenance and exposes external citations separately.

## Team decisions and boundaries

Agree on a model with verified access, service budgets and a corpus/dataset freeze. Review the
new draft labels, especially multi-page sufficiency and course-v2 paraphrases. Perform blinded
semantic ratings, reporting all attempts, errors and abstentions. Compare course-only adaptive
investigation first; report web access as an additional capability with its own evaluation.
Measure whether any quality gain warrants extra latency/calls, rather than presuming it does.

Long-term learner profiles, memory/timeline adaptation, audio, learned skill routing, cooperating
agents, vector search and slide-image inspection remain deferred. The current reviewer, HTML
reader and lexical retriever have the limits described above. No push, deployment, frontend
switch-over or online report edit occurred.

See [integration provenance](PROVENANCE.md) and the actual [Mermaid architecture](architecture.mmd).
