# Why agent runs end in budget_exhausted — 2026-11-22

Three questions (1.1, 1.2, 1.3 of `eval/permuted_bank.json`), course-only,
the 3,179-passage index, gpt-4o-mini through `--provider openai`. The two
files differ in one thing: whether `--policy-format-example` appended a
worked submit_answer example to POLICY.

The agent is not getting the questions wrong. It is not getting its
answers past its own submission path.

## Two blockers, in series

### 1. The inline-citation rule has no example

POLICY states it in one clause among about twenty:

> Only cite evidence in registry, using [exact_id] inline and matching
> structured IDs.

With the policy as-is, no submission in any of the three questions
satisfied it. The model wrote a correct, well-formed answer and simply
omitted the brackets. It was shown the exact rejection message
(`Inline markers must match cited_passage_ids exactly`) up to eleven
times per question and changed its wording each time, never the brackets.

gemini-3.5-flash-lite fails the same way: 14 inline-marker mismatches
across the 20-question run in
`results/live-agent-comparison-2026-11-14/gemini35-pilot30-paced`. Two
vendors, two structured-output mechanisms, the same clause.

Appending one worked example fixed question 1.2 outright: three
submissions, all four `check_submission` rules passing. 1.1 and 1.3 still
failed, so the example is not sufficient on its own, but the direction is
established.

| | A: policy as-is | B: policy + example |
|---|---:|---:|
| 1.1 submissions passing all four format rules | 0/3 | 0/3 |
| 1.2 | 0/3 | **3/3** |
| 1.3 | 0/3 | 0/3 |
| submissions that reached the semantic reviewer | 0 | 3 |

### 2. Acceptance is a conjunction of four unconditional booleans

```python
accepted = all(getattr(review, k) for k in Review.model_fields if k != "feedback")
```

Question 1.2 is the only one that got far enough to show this. All three
of its submissions were well-formed and the reviewer returned:

    addresses_original_question                True
    claims_supported                           True
    course_authority_respected                 True
    contradictions_and_uncertainties_handled   False

three times, with feedback that praises the answer: "The candidate
correctly identifies that the mean and standard deviation should be
calculated from the training set only..."

The question is a four-option factual MCQ. There are no contradictions in
the cited evidence and no uncertainty to handle, so there is nothing the
model can write to turn that flag True. One `False` in a four-way `and`
rejects a submission the reviewer otherwise endorses on every count.

After three rejections `max_submissions` is spent and the question is
recorded as `budget_exhausted`.

**This is the more serious of the two.** A format failure wastes budget
and can be repaired from the prompt. This one rejects answers that are
correct, grounded and correctly cited, and no prompt change reaches it.

## Scale

Across all three archived runs — 96 questions, 42 failures — 50% are
submissions rejected on their way out (`budget_exhausted` 16,
`citation_validation` 5), 45% are model-service errors, and none are
caused by retrieval quality.

## Files

    A-policy-as-is.jsonl        runs/t3.jsonl
    B-policy-with-example.jsonl runs/t3-example.jsonl

`--policy-format-example` defaults to off; POLICY itself is unchanged, so
the archived runs stay comparable.
