# Part 3 — Evaluation: method, metrics, and setup

This section is fixed. It does not depend on which model the agent ends up
running on. Only the numbers in the result tables change.

Everything below is reproduced by one command:

    python eval/report_tables.py --out results/<date>

which recomputes every table from the raw `runs/*.jsonl` records. Nothing is
copied from an earlier summary, so a table cannot drift from the data behind it.

## 1. What we are evaluating

The system is a bounded tool-using agent wrapped around a language model. It
retrieves from the course corpus, cites the passages it used, and may abstain.
The question an evaluation has to answer is therefore not only "is it accurate"
but "does the wrapper earn its cost".

We evaluate three things:

1. **Accuracy** against the same model with no wrapper.
2. **Selective prediction** — when the system does answer, how often is it
   right, and does it decline the questions it would get wrong?
3. **Where the wrapper's gains come from** — retrieval, the arithmetic tool, or
   neither.

## 2. Conditions

All conditions run the **same model** (gpt-4o-mini, temperature 0) so that the
comparison isolates the harness rather than the model.

| condition | what it is | why it is here |
|---|---|---|
| closed-book | the model alone: no slides, no web, one call per question | the baseline the wrapper has to beat |
| agent | retrieval over the course corpus, citations, abstention, calculator | the system under test |
| retrieval-only floor | first retrieval result, no judgement, never abstains | shows what the score is worth without reasoning |

The agent runs `--course-only` (web disabled) unless stated. The calculator is
controlled separately by `--calculator` / `--no-calculator`.

## 3. Datasets

| set | n | source | overlap with the bank |
|---|---:|---|---|
| practice bank | 167 | midterm practice book, options shuffled with a fixed seed | — |
| computational subset | 56 | selected from the bank by question type | subset |
| held-out topics | 15 | GAN, VAE, KV cache, MoE, decoding, SimCLR, OOD, diffusion, LoRA | **none** |
| midterm | 50 | the real midterm, multiple choice only | **none** |

**How the computational subset was selected.** A mechanical rule over all 167:
the stem contains a digit, the question has at least three options, and at least
75% of the options are numeric-dominated. 55 match; one more (`1.12`) is added
by hand with its reason recorded, because it asks for precision and recall but
writes its options as prose. 56 of 167, 33.5%. Every selected stem is stored in
`question-taxonomy.json` so the classification can be read rather than trusted.

**Why 6 midterm questions are excluded.** They carry an empty option map and a
free-form answer (`3`, `(3,5,5,4)`, `39`); two of them refer to a figure that is
not in the dataset and cannot be answered without it.

**A note on `inSlides`.** The field marks whether a gold supporting passage was
annotated, not whether the slides cover the topic. It is True for exactly the
151 bank questions that carry gold and False for the 16 that do not. The corpus
does cover the held-out topics — 92 passages match GAN, 119 match "variational
autoencoder", 22 match LoRA — so those 15 are a held-out **retrieval** set, not
an abstention set.

## 4. Metrics

| metric | definition | why |
|---|---|---|
| accuracy | correct ÷ all questions in the set | the conventional headline; abstentions and errors count against it |
| **precision when answered** | correct ÷ questions the system answered | what a user experiences when the system does speak |
| coverage | answered ÷ all questions | the price paid for precision; always reported next to it |
| decline selectivity | decline rate on questions the control gets wrong, against the rate on ones it gets right | separates informed abstention from random silence |
| format-gate pass rate | submissions accepted by `check_submission` ÷ submissions | isolates harness defects from model quality |
| model calls per question | total requests ÷ questions | cost |

Precision is never reported without coverage. A system that answers one
question correctly has 100% precision and is useless.

## 5. Experimental discipline

Four rules, each adopted after it caught a real error in this project:

1. **One instrument.** Every cell in every table is produced by the same
   function over the raw records. Counts quoted in an earlier write-up are not
   reused. This was adopted after a comparison turned out to be measuring two
   different parsers rather than two models.
2. **One variable per comparison.** The calculator A/B differs by one CLI flag
   on one commit. When the provider and the prompt changed together earlier, the
   result was uninterpretable.
3. **Pin the code.** Each result directory carries a manifest with the commit
   and the sha256 of every source file the run touched, plus the exact command.
   An archived run whose `agent.py` hash matched nothing in the repository could
   not be reproduced, and that is the failure this prevents.
4. **State the denominator.** Accuracy over 56 computational questions and
   accuracy over 167 are different quantities and are never put in one column.

## 6. Threats to validity

- **One provider.** Every number is gpt-4o-mini. A schema incompatibility
  specific to OpenAI strict mode (`limit: extra_forbidden`) accounts for a large
  share of failed tool calls and would not occur on Gemini, so the agent may
  score differently there.
- **One run per condition.** Temperature is 0, which removes sampling variance,
  but no run-to-run variance is estimated.
- **Benchmark headroom.** Closed-book answers 134 of 167. Of the 33 it misses,
  22 need arithmetic and 1 has no annotated support, leaving 10 questions that
  retrieval could address — 6% of the bank. A benchmark a bare model solves at
  80% has limited power to show what retrieval adds.
- **No web condition.** The web tools have never been exercised; `TAVILY_API_KEY`
  has never been set. Web results are also not reproducible, so any web
  condition is reported separately and not placed in a table with the rest.
