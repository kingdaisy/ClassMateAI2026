# Format alignment: evaluation ↔ Part 1 / Part 2

> Decision (2026-11-09): **evaluation adapts to Part 2's trace format.** Part 2's
> `CourseResult` and the JSONL record written by `workflow.record()` (`schema_version` 1)
> are the canonical run format. Nothing in Part 2 has to be renamed.
>
> Read from branch `prototype/course-qa-v1`: `backend/course_workflow/{workflow,schemas,
> interfaces,api,evaluation,models}.py`, `corpus/db.py`, `data/evaluation/course_path_dev_v1/*`.

---

## 1. How Part 2's record maps to what we score (`adapters.py`)

| we score | read from Part 2 record | note |
|---|---|---|
| path | `result.status`: answered → `slide`, abstained → `none`, error → error | becomes `web` once `result.path` exists |
| choice | `result.choice` if present, else `Answer: X` parsed from `result.answer_text` | |
| cited pages | `result.citations[].source_filename` + `page_number` | filename compared by basename |
| retrieved pages | `retrieved_passages[].source_filename` + `page_number` | gives retrieval hit, separate from citation hit |
| gate decision | `evidence_assessment.decision` | sufficient / insufficient / conflicting |
| gate score | `evidence_assessment.confidence` | **missing today** → no risk–coverage curve yet |
| abstain reason | `result.abstention_reason` | |
| error | `result.error_category` | never counted as abstention |
| latency | `timings_ms.total` | |
| model calls | `len(model_calls)` | includes repair attempts |
| model | `model_identifier` | |

Part 2's record has no question id, so `run_system.py` wraps each record:
`{"id", "condition", "prompt_format", "trace": <record>}`.

## 2. Small additions requested from Part 2

| # | change | where | why |
|---|---|---|---|
| 1 | `options: dict | None` on `QuestionInput` + `choice` on `CourseResult` | `schemas.py`, `run_course_question` | 167 MCQs auto-graded without parsing text. **Until then** `run_system.py` puts options into the question text and parses `Answer: X`. |
| 2 | `confidence: float` (0–1) on `EvidenceAssessment` | `schemas.py`, `ASSESS_POLICY` | risk–coverage curve / AURC. Decision logic unchanged. |
| 3 | a mode switch: `course-only` / `course+web` | `run_course_question` | ablation (slide-only vs full system) |
| 4 | web node: insufficient → web search → answer with `path="web"`, `labeled_background=true`, URL citations | `workflow.py` | decided 2026-11-06; can go in the report's updated plan |

`runner` detects #1 automatically (`options` in the function signature) and the adapter
picks up #2–#4 as soon as the fields appear. No eval code change needed.

## 3. Part 1 ↔ Part 2 glue

The live API currently uses `FixtureRetriever` (38 hand-picked pages), not Part 1's SQLite
index. `corpusdb_retriever.py` implements Part 2's `Retriever` protocol over
`CorpusDB.search(question, k=, corpus_id=)`; move it into `backend/` when the branches merge.
Fixture retrieval is fine for a plumbing check but **must not be reported as retrieval results**.

## 4. Corpus decision needed (blocks citation recall on the 167 MCQs)

| | PDFs |
|---|---|
| Part 2 dev pack corpus `csci566_six_decks_…` | block2 (213p), block3 (**278p**), block4 CNN, block5 RNN/LSTM/Transformer, block6 GNN, block7 training/transfer |
| `main/materials/slides` | block1 (352p), block2 (213p), block3 (**272p**), block6 (225p), **midterm-review (250p)** |
| 167-MCQ gold pages | all point to **F26-midterm-review-250p.pdf** |

Recommendation: one `corpus_manifest.json` (filename + sha256 + page count) containing the six
decks **plus** the midterm-review deck; ingest exactly those into SQLite. Resolve the block3
272p vs 278p version. Without the review deck in the index, MCQ citation/retrieval hit are 0 by
construction, while accuracy is still valid.

## 5. Model must match

Part 2 runs Gemini. Note `GeminiModel` defaults to `gemini-3.8-flash`, while `api.py` defaults
to `gemini-3.5-flash-lite`; pick one. Closed-book was run on gpt-4o-mini (79.6%) and must be
re-run on the same Gemini model: `run_closedbook.py --provider gemini --model <same id>`.

## 6. Evaluation sets after merge

| set | items | scored by | role |
|---|---|---|---|
| `course_path_dev_v1` (Part 2) | 18 open (14 answer / 4 abstain) | `grade_open.py`: status match + citation hit auto; answer units / prohibited claims by blinded human rating | development, acceptance |
| practice bank v2 | 167 MCQ | `grade.py` auto | main quantitative results |
| Spring 2024 midterm | 50 auto-gradable MCQ | `grade.py` | held-out (partly overlaps with the practice bank) |
| Fall 2026 midterm + official key | `<TBD>` | `grade.py` | **best held-out set**; run once, after everything is frozen |
| out-of-slides v0 | 15 MCQ (draft) | `grade.py` | web-path / abstention check |
