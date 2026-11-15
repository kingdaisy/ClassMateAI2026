# EVAL_CONTEXT.md — Evaluation (Part 3) working context

> Agent/LLM-friendly summary of the planning session for the evaluation part of ClassMateAI2026.
> Source: chat session on 2026-11-06 between the evaluation owner (Tiffany) and Claude.
> Language note: the team communicates in Chinese; this file is in English with key Chinese terms kept where they were used.
> **Rule for any agent reading this: never invent numbers. Anything not measured is written `<TBD>`.**

---

## 1. Project and roles

- Course: USC CSCI 566 (Fall 2026), 4-person group project.
- Midterm **progress report due 2026-11-15** (one PDF per group). Required sections per instructor (Piazza): progress so far, literature review, initial results, updated plan. Format free.
- Pipeline (team diagram):
  1. **Document preparation** (2 people): extract text from course slides, chunk, **preserve filename + page number**, build search index (repo shows `corpus/`, `materials/`, "create SQLite").
  2. **LangGraph workflow** (1 person): per question → retrieve course passages → evidence-sufficiency gate → answer with citations / fallback / abstain.
  3. **Experiment & evaluation** (Tiffany, this file): question sets, answer keys, run records, independent scoring, results table, risk–coverage curve.
- Part 3 is designed to **not depend on** parts 1–2 progress until the final runs.

> Note: an earlier personal demo (ClassMateAI router V0/V1/V1b/V2 + ReAct agent with four sources) is **not** the group project. Do not use its conditions or `closedbook.js` shuffling.

---

## 2. System behavior (decided 2026-11-06)

**Web fallback is ON.**

```
question → search slides → gateScore (0–1)
             ├─ enough        → path = "slide"  answer from slides, cite file + page
             └─ not enough → web search
                              ├─ enough     → path = "web"   answer, label "非课件内容" (not from course slides), cite URLs
                              └─ not enough → path = "none"  abstain, give reason
```

- No "general knowledge (通识)" classification is needed for evaluation now. If part 2 keeps a direct general-answer branch, log it as `path = "general"`; label later only if router accuracy must be evaluated.
- Abstention should be rare. Legitimate cases: neither slides nor web suffice; question out of scope. "Abstains immediately on answerable questions" = bug / over-caution.

---

## 3. Interface contract (Part 3 ↔ Part 2)

> **Superseded 2026-11-09:** evaluation now adapts to Part 2's existing trace format instead of
> asking for the dict below. See §10 and `eval/ALIGNMENT.md`. The fields below remain the
> *target* semantics; `adapters.py` maps Part 2's record onto them.

Part 2 delivers **one Python function**; Part 3 calls it and runs all experiments.

```python
def answer(question: str, options: dict | None, mode: str = "slide+web") -> dict:
```

### Inputs
| param | meaning |
|---|---|
| `question` | question text |
| `options` | MCQ: `{"A": "...", "B": "...", "C": "...", "D": "..."}`; open question: `None` |
| `mode` | **evaluation switch (ablation), not a routing decision.** The system still decides slide vs web by itself (recorded in `path`). |

| mode | effect |
|---|---|
| `"slide+web"` | full system (default; what real users get) |
| `"slide"` | web disabled; slides only; abstain if insufficient |
| `"web"` | slides disabled; web only |

### Output (dict)
```json
{
  "answer": "full answer text",
  "choice": "B",
  "path": "slide",
  "gateScore": 0.82,
  "retrieved": [72, 73, 74],
  "citations": [73, 74],
  "abstained": false,
  "abstainReason": null,
  "labeledBackground": false,
  "latencyMs": 1830,
  "llmCalls": 2,
  "model": "gpt-4o-mini",
  "error": null
}
```

**Required:** `choice`, `path`, `gateScore`. Others may be `null` initially.

| field | meaning / use |
|---|---|
| `answer` | full text; human scoring for open questions |
| `choice` | MCQ letter → correctness vs answer key; `null` for open questions |
| `path` | `"slide"` / `"web"` / `"none"` → route distribution |
| `gateScore` | 0–1 confidence that slide evidence suffices. **Must be continuous** (boolean gives one point, no curve) → risk–coverage / AURC |
| `retrieved` | slide pages the retriever returned |
| `citations` | pages actually cited (URLs for web; `[]` if abstained) |
| `abstained`, `abstainReason` | abstention + stage/reason (e.g. `"slide_gate: not covered"`, `"web: no reliable source"`) |
| `labeledBackground` | answer labeled "not from course slides"; **must be true when `path == "web"`** |
| `latencyMs`, `llmCalls` | cost |
| `model` | must match the closed-book model for a fair comparison |
| `error` | crash / parse failure → counted as `error`, **never as abstention** |

**retrieved vs citations (diagnosis):** gold page missing from `retrieved` → retrieval failure; present in `retrieved` but not in `citations` → generation failure.

### Rules
1. **Page numbers start at 1** and match what a PDF viewer shows (question-bank gold pages use this numbering). Must be confirmed with Part 1.
2. `temperature = 0` where possible.
3. Put the function at a fixed path (suggested `eval_api.py`).
4. The function does **not** receive question IDs or answer keys; the eval harness adds `id`, `condition`, `seed`, answer key.

---

## 4. Evaluation data

| asset | details |
|---|---|
| Practice bank | 167 MCQs, 7 parts (p.4–249 of the 250-page Fall 2026 midterm review deck). Fields: `id, part, q, options{A–D}, answer, gloss, gold[pages]`. Parsed from `CSCI_566_Midterm_Practice_Bank_v2_English_250-page_deck.pdf`. |
| Gold pages | **151** questions have page labels (161 distinct pages, p.6–249). 16 have none in the source: 1.20, 2.7, 2.9, 2.12, 2.18, 2.22, 2.31, 2.34, 3.12, 3.16, 3.22, 3.27, 3.29, 5.17, 7.2, 7.13. (Earlier notes said 152 — the parsed count is 151.) |
| Answer skew (original) | A 31 / B 105 / C 24 / D 7 → "always B" = 62.9%. |
| Shuffled bank | `permuted_bank.json`, seed **20261106**, distribution A 37 / B 44 / C 45 / D 41 ("always X" = 22–27%). **All conditions must use this file.** Correct-option text verified unchanged for every item. |
| Past midterm (held-out) | Spring 2024, 56 questions; 50 standard 4-option MCQs auto-gradable; 6 excluded (numeric/figure): M4, M19, M20, M26, M32, M33. |
| Held-out caveats | Some practice items are adapted from this midterm (e.g. 1.2 ↔ M22; 1.5 "adapted from archived midterm"), so it is **not fully independent**. Official key suspected wrong on M22, M3, M31. M56 is a course-logistics question (grading curve), not slide content. Check whether the midterm PDF is publicly searchable (web-path leakage). |
| Out-of-slides set (draft) | 15 MCQs in `extra_out_of_slides.json` (GAN, VAE, KV cache, MoE, decoding, Transformer, self-supervised, LLM, OOD, diffusion, LoRA), `inSlides: false`. **Must be verified against the 250-page deck** before use. Needed for the web-path half of the 2×2 table. |

---

## 5. Results so far

| condition | model | n | correct | accuracy | errors |
|---|---|---|---|---|---|
| Closed-book (no slides, no web) | gpt-4o-mini, temp 0, prompt `cb-v1` | 167 | 133 | **79.6%** | 0 |

- Interpretation: at the top of the 60–80% "tight" band (95% CI ≈ ±6 pp). Most items are answerable from parametric knowledge; retrieval headroom is concentrated in the **34 closed-book errors**.
- Decision thresholds used: <60% bank usable; 60–80% tight → focus on closed-book-wrong items; >80% → filter items.
- Draft report sentence: "Without course materials, gpt-4o-mini answers 79.6% of 167 practice questions correctly (options shuffled with a fixed seed; chance ≈ 25%). Retrieval headroom is concentrated in the remaining ~20% of items."
- Everything else: `<TBD>` (slide-only, web-only, slide+web accuracy; citation recall; route split; wrong-abstention rate; AURC; latency).

---

## 6. Metrics computed by `grade.py`

| metric | definition |
|---|---|
| Accuracy (abstain = wrong) | correct / all |
| Accuracy (answered only) | correct / answered |
| Route split | counts of slide / web / none |
| Per-path accuracy | slide-path and web-path accuracy separately |
| Citation hit / page recall | only on slide path and gold-labeled items |
| Wrong-abstention rate | abstained among `inSlides = true` items (should be ≈ 0) |
| Label honesty | share of web-path answers with `labeledBackground = true` (target 100%) |
| Risk–coverage / AURC | sweep `gateScore` threshold |
| 2×2 routing table | {answer in slides, not in slides} × {went slide, went web, abstained} |

Both accuracy variants are always reported together (prevents "abstain more, score higher").

### Experimental conditions
| condition | how |
|---|---|
| Closed-book | `run_closedbook.py` ✅ |
| Slide-only | `answer(..., mode="slide")` `<TBD>` |
| Web-only | `answer(..., mode="web")` `<TBD>` |
| Slide + web (full) | `answer(..., mode="slide+web")` `<TBD>` |

Extra analysis: items where the course convention differs from common web usage (e.g. the deck's momentum convention) → web-path accuracy on these shows why slides-first matters.

---

## 7. Toolkit (`eval/` on branch `eval`)

| file | purpose |
|---|---|
| `adapters.py` | reads Part 2's trace (`schema_version` 1) or closed-book records → one normalized record; filename-aware page matching |
| `run_system.py` | calls Part 2's `run_course_question` per item (MCQ bank or open `questions.jsonl`), saves `{id, condition, trace}`; `--dry` for plumbing tests |
| `corpusdb_retriever.py` | Part 2 `Retriever` over Part 1 `CorpusDB.search` (SQLite FTS5); move into `backend/` after merge |
| `grade_open.py` | Part 2's 18-item dev pack: status match, citation hit, blinded rating sheet + separate key |
| `ALIGNMENT.md` | field mapping, asks for Part 2, corpus/model decisions |
| `bank.json`, `permuted_bank.json`, `midterm.json`, `extra_out_of_slides.json` | evaluation data (see §4) |
| `parse_pdfs.py` | PDFs → `bank.json`, `midterm.json` |
| `permute_bank.py` | fixed-seed option shuffle → `permuted_bank.json` (now also writes `gold_file`) |
| `run_closedbook.py` | closed-book baseline (OpenAI-compatible, Anthropic, **Gemini**; stdlib only; `--limit`, `--condition`, `--provider dry`) |
| `grade.py` | any mix of record formats + bank → `report.md`, `summary.csv`, `risk_coverage.csv`; adds retrieval hit, label honesty, latency, calls |
| `make_mock.py` | mock data (tagged `"mock": true`) to test the grader; mock numbers are meaningless |
| `meeting_message.md` | message to teammates (page numbering, output format, gateScore) |
| `eval_interface.md` | human-readable version of sections 3–5 |

Run closed-book:
```bash
export OPENAI_API_KEY=...        # never commit keys
python3 run_closedbook.py permuted_bank.json closedbook.jsonl --provider openai --model gpt-4o-mini
python3 grade.py permuted_bank.json closedbook.jsonl results/
```

---

## 8. Principles (do not break)

1. Never fabricate numbers; unmeasured = `<TBD>` plus how to measure.
2. All conditions share `permuted_bank.json` (seed 20261106). A shuffle mismatch silently destroys accuracy (mock test: 80% → 17%).
3. The system never sees question IDs or answer keys.
4. `gateScore` must be continuous.
5. Errors ≠ abstentions.
6. Report accuracy both ways.
7. Rubrics for human scoring are fixed before scoring; blind (hide condition, shuffle order); re-score 20% a week later for self-consistency.
8. Midterm questions are held-out: don't tune on them.
9. Don't filter items by "closed-book wrong" alone (selection bias overstates retrieval gains); use a priori content rules, report the closed-book-wrong subset as analysis.
10. Closed-book and system must use the same model; rerun closed-book if Part 2 uses a different model.
11. Don't propose rewriting the system in another framework; it produces no experimental results.

---

## 9. Open items / next steps

- [ ] Confirm with Part 1: page numbering starts at 1; same 250-page deck version; SQLite schema fields.
- [ ] Confirm with Part 2: `answer()` signature, `mode` switch, continuous `gateScore`, model name.
- [ ] Error analysis of the 34 closed-book misses by part/topic (needs `closedbook.jsonl`).
- [ ] Rerun closed-book with a second seed (stability).
- [ ] Closed-book on the 50 auto-gradable midterm items and on the out-of-slides set.
- [ ] Verify the 15 out-of-slides questions against the deck.
- [ ] Write `run_system.py` (loop over bank → `answer()` → `records.jsonl`; stub function until Part 2 delivers).
- [ ] Open-ended set (20–30 student-style questions) + fixed rubric (needed for "unsupported claims" metric; can go into the updated plan for the midterm report).
- [ ] Draft report sections: Experimental Design + Initial Results.
- [ ] Decide the corpus manifest (six decks + midterm-review-250p; resolve block3 272p vs 278p).
- [ ] Pick one Gemini model id; re-run closed-book on it (`--provider gemini`).
- [ ] Wire `corpusdb_retriever.py` into Part 2 (replace `FixtureRetriever` for real runs).
- [ ] Convert the Fall 2026 midterm + official key into the bank format (final held-out set).
- [ ] Rotate the OpenAI API key that was exposed in screenshots during the session.

Minimum for 11/15: closed-book number + this design + a working grader.

---

## 10. Changelog

### 2026-11-09 — align evaluation to Part 2's implementation

Read branch `prototype/course-qa-v1` (Part 2 LangGraph backend, Part 1 corpus with OCR,
18-item dev pack). Findings:

- Workflow: `retrieve → assess → generate | abstain → record`; Gemini; validated citations;
  rich JSONL trace (`schema_version` 1). **No web node yet.**
- Gate output is categorical (`sufficient` / `insufficient` / `conflicting`); **no continuous score**.
- `QuestionInput` has no `options`; `CourseResult` has no `choice`.
- `Passage.page_number` is one-based (`ge=1`) → matches the question bank.
- Live API uses `FixtureRetriever` (38 hand-picked pages), **not** Part 1's SQLite index.
- Part 2 corpus = six decks (blocks 2–7); **midterm-review-250p is not included**, but all
  167-MCQ gold pages point to it. block3 exists as 272p (`main`) and 278p (prototype).
- Model default differs inside Part 2: `GeminiModel` → `gemini-3.8-flash`, `api.py` → `gemini-3.5-flash-lite`.

Decision: **evaluation adapts to Part 2's trace; Part 2 renames nothing.** Asks reduced to four
additive fields/nodes (`options`/`choice`, `confidence`, mode switch, web node).

Changes in `eval/`:

| file | change |
|---|---|
| `adapters.py` | **new.** Part 2 trace / closed-book / legacy records → normalized record. `status` → path, `citations[].page_number` → cited pages, `retrieved_passages` → retrieved pages, `len(model_calls)` → calls, `timings_ms.total` → latency. Reads `confidence`, `choice`, `path`, `labeled_background` when they appear. Parses `Answer: X` when `choice` is absent. |
| `grade.py` | **rewritten** on top of `adapters.py`. Gold pages carry filenames; matching uses filename + page. New metrics: retrieval hit, label honesty, unparsed answers, gate-decision counts, mean latency / calls, model per condition. Reports when no continuous gate score exists. |
| `run_system.py` | **new.** Runs Part 2's real graph over the bank or an open `questions.jsonl`. Options go into the question text until `run_course_question` accepts `options` (detected automatically). `--retriever corpusdb` (real) or `fixture` (plumbing only). `--dry` produces trace-shaped mock records. |
| `corpusdb_retriever.py` | **new.** Implements Part 2's `Retriever` over `CorpusDB.search(question, k=, corpus_id=)`. |
| `grade_open.py` | **new.** For `course_path_dev_v1`: expected vs actual status, citation hit on `gold_evidence_pages`, "cited only related-but-insufficient pages", blinded `rating_sheet.csv` + `rating_key.csv` (seed 20261106). |
| `run_closedbook.py` | Gemini provider (REST, `x-goog-api-key`, temperature 0); `--condition` flag. |
| `permute_bank.py` / `permuted_bank.json` | adds `gold_file = F26-midterm-review-250p.pdf`; shuffle verified identical to the 2026-11-06 version. |
| `ALIGNMENT.md` | **new.** Mapping table, Part 2 asks, corpus and model decisions, evaluation-set roles. |

Tests run (mock data only — **no new real numbers**): closed-book + trace-shaped system runs
graded together; today's exact Part 2 record shape (no `confidence`) → `gate_score = null`;
choice parser cases; open-set grading and rating sheet on a mock pack in Part 2's key format;
legacy mock format still grades.

New evaluation-data note: the instructor released the **Fall 2026 midterm + official answer key
with explanations**. Use it as the final held-out test set (run once, after prompts/thresholds are
frozen); never as prompt examples; keep it in the private repo only. Not yet converted (`<TBD>`).

Open items added: corpus manifest incl. midterm-review deck; pick one Gemini model id and re-run
closed-book on it; wire `corpusdb_retriever` into Part 2; convert Fall 2026 midterm.

### 2026-11-06 — initial planning
Interface draft, closed-book baseline (gpt-4o-mini 79.6%), question-bank parsing, grader v1.
