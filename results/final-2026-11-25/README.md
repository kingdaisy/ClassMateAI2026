# Final evaluation data — 2026-11-25

Four runs, all on `2a35d41` with **no local code modifications**. The calculator
and the schema transport are Jackson's own CLI flags. Model is gpt-4o-mini,
temperature 0, throughout — so the agent and the closed-book control differ in
the harness around the model, not in the model.

Exact commands and source hashes are in `manifest.json`.

## Files

| file | what it is | n |
|---|---|---|
| `closedbook-167.jsonl` | no slides, no web, one call per question | 167 |
| `agent-167-calc-on.jsonl` | the agent, course-only, calculator on | 167 |
| `agent-56comp-calc-off.jsonl` | the A/B control, calculator off | 56 |
| `agent-56comp-calc-on.jsonl` | the A/B treatment, calculator on | 56 |
| `bank-computational-56.json` | the 56 computational questions | 56 |
| `question-taxonomy.json` | how those 56 were selected, with every stem | 167 |

## 1. The calculator A/B — 56 computational questions

Same commit, same questions, same transport. One flag differs.

| | `--no-calculator` | `--calculator` |
|---|---:|---:|
| answered | 12 | 25 |
| **correct** | **9** | **24** |
| accuracy (of 56) | 16.1% | 42.9% |
| submissions | 26 | 30 |
| passed the format gate | 26 (100%) | 30 (100%) |
| reviewer accepted / rejected | 12 / 14 | 25 / 5 |
| calculate calls succeeded | 0 | 137 |
| calculate calls failed | 269 | 215 |
| model calls | 586 | 489 |

Per question: 21 are answered correctly only with the calculator on, 6 only with
it off, 3 both ways.

Replication: the same A/B on the previous commit `9c1d1c2` (model timeout 30s
rather than 60s) gave 8/56 and **24/56**. The treatment arm reproduces exactly.

### Why `calculate` still fails 215 times with the calculator on

| reason | count |
|---|---:|
| `Unsupported arithmetic syntax` | 97 |
| `Invalid arguments: limit: extra_forbidden` | 89 |
| `SyntaxError` | 24 |
| `Expression too complex` | 5 |

The second one is OpenAI-specific. Strict mode cannot express an optional
field — every property must appear in `required` — so `_strictify` rewrites the
flat `ActionArguments` as all-required-nullable and the model fills unused
fields with invented values (`limit: 1` on a `calculate` action). Gemini
receives the schema unmodified and does not hit this. These runs use
`--schema-transport inline`, which removes the forcing but not the behaviour.

## 2. The full bank — 167 questions

| | answered | correct | accuracy (of 167) | **precision when answered** |
|---|---:|---:|---:|---:|
| closed-book gpt-4o-mini | 167 | 134 | 80.2% | 80.2% |
| **agent, same model** | 90 | 87 | 52.1% | **96.7%** |
| retrieval-only floor | 167 | 37 | 22.2% | 22.2% |

Agent run: 134 submissions, 134 passed the format gate (100%), reviewer accepted
90 and rejected 44, 8.2 model calls per question.

### Closed-book, split by question type

| denominator | n | correct | accuracy |
|---|---:|---:|---:|
| whole bank | 167 | 134 | 80.2% |
| non-computational | 111 | 100 | 90.1% |
| computational | 56 | 34 | 60.7% |

### What the agent did on each question the control got right or wrong

| | agent correct | agent wrong | agent declined | total |
|---|---:|---:|---:|---:|
| closed-book correct | 77 | **3** | 54 | 134 |
| closed-book wrong | 10 | **0** | 23 | 33 |
| total | 87 | 3 | 77 | 167 |

- Declines are selective: **70%** on the questions the control gets wrong,
  **40%** on the ones it gets right.
- On the 33 questions the control gets wrong, the agent is **never wrong** — it
  either answers correctly (10) or declines (23).
- Recovered 10, lost 3.
- Cost of the coverage drop: 54 questions the control answers correctly and the
  agent declines (13 of them computational).

### Where the 10 recovered questions came from

| source | n | ids |
|---|---:|---|
| the calculator | 8 | 1.18, 2.4, 2.19, 2.25, 3.11, 4.7, 4.12, 5.13 |
| retrieval | 2 | 1.14, 4.17 |

Before the run we identified 10 questions as the theoretical space for
retrieval: closed-book wrong, non-computational, answer present in the slides
(1.14, 1.17, 3.3, 3.21, 4.17, 5.9, 6.10, 6.13, 7.5, 7.8). The agent recovered
**2 of those 10**. The coincidence of both numbers being 10 is a coincidence;
the sets overlap in two elements.

## 3. What the data supports

1. **Quota was never the cause.** In the 2026-11-22 baseline, 156 of 167
   questions ran with no service error at all and still answered nothing.
   Switching to a fully-funded account changed nothing.

2. **The submission format gate was the cause.** 317 of 317 schema-valid
   submissions were rejected by one rule, and `review_accepted()` never ran.
   After the fix, 134 of 134 submissions pass and all 134 reach the reviewer.

3. **Tool gating is worth 15 questions.** `--course-only` used to disable the
   calculator along with the web. Decoupling them: 9 → 24 correct of 56, with
   **17% fewer model calls**. Reproduced across two commits.

4. **The agent trades coverage for precision, and the trade is selective.**
   96.7% precision against 80.2%, declining 70% of the questions the control
   gets wrong versus 40% of the ones it gets right, and never answering wrong on
   the control's errors.

5. **The gains came from the tool, not from retrieval.** 8 of the 10 recovered
   questions came from arithmetic; retrieval delivered 2 of the 10 available to
   it.

## 4. What the data does not support

- That the agent is more accurate than the model it wraps. On plain accuracy it
  is not: 52.1% against 80.2%.
- That retrieval and citation are carrying the result. They recovered two
  questions.
- That 96.7% precision generalises. It is one model, one bank, one run, and the
  coverage it is bought with is 54%.
- Anything about Gemini. Every number here is gpt-4o-mini. The
  `extra_forbidden` failures are OpenAI-specific and would not occur on Gemini,
  so the same agent may score differently there.

## 5. A held-out set — 15 questions, no overlap with the bank

`eval/extra_out_of_slides.json`. Fifteen questions on GAN, VAE, KV cache, MoE,
decoding, SimCLR, OOD, diffusion and LoRA, with ids `x1`–`x15` and no overlap
with the 167.

A note on the name. `inSlides` is False for all fifteen, but that field marks
whether a **gold supporting passage was annotated**, not whether the slides
cover the topic. It is True for exactly the 151 bank questions that carry gold
and False for the 16 that do not. The corpus does cover these topics — 92
passages match GAN, 119 match "variational autoencoder", 22 match LoRA — and
several state the answer almost verbatim, e.g. "LoRA Learns a Change to a Frozen
Weight Matrix … keep the pretrained matrix W fixed." So this is a held-out
**retrieval** set, not an abstention set.

| | answered | correct | wrong | declined | accuracy (of 15) | precision |
|---|---:|---:|---:|---:|---:|---:|
| closed-book | 15 | 15 | 0 | 0 | 100% | 100% |
| agent | 12 | 12 | **0** | 0 | 80.0% | **100%** |

The agent lost 3 to exhausted budget and answered nothing wrong. 14 submissions,
14 passed the format gate, the reviewer accepted 12 and rejected 2 (`x9`, `x15`,
both on `claims_supported`). 6.1 model calls per question.

Closed-book scores 15/15 here, so this set has no headroom either: the agent can
only lose, and it lost 3.

**What it adds: the precision result replicates out of sample.**

| | answered | correct | precision |
|---|---:|---:|---:|
| the 167 bank | 90 | 87 | 96.7% |
| 15 held-out | 12 | 12 | 100% |
| **pooled** | **102** | **99** | **97.1%** |

The fifteen took no part in any earlier analysis or in selecting the
computational subset.
