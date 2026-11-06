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

## 7. Toolkit (local `eval/` folder; not yet committed)

| file | purpose |
|---|---|
| `parse_pdfs.py` | PDFs → `bank.json`, `midterm.json` |
| `permute_bank.py` | fixed-seed option shuffle → `permuted_bank.json` |
| `run_closedbook.py` | closed-book baseline (OpenAI-compatible or Anthropic; stdlib only; `--limit`, `--provider dry`) |
| `grade.py` | records + bank → `report.md`, `summary.csv`, `risk_coverage.csv` |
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
- [ ] Rotate the OpenAI API key that was exposed in screenshots during the session.

Minimum for 11/15: closed-book number + this design + a working grader.
