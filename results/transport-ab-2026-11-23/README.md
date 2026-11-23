# Transport A/B — is strict mode the reason gpt-4o-mini never writes inline markers?

## Why this run exists

The 167-question gpt-4o-mini baseline (`results/openai-baseline-2026-11-22/`) answered
0 questions. Every one of its 333 submissions was rejected, and 317 of them by the same
rule: the inline `[passage_id]` markers in `answer_text` must equal `cited_passage_ids`
exactly. The model never once wrote one.

Gemini, on the same policy, did write them — 25 of 34 answers in the 20-question run and
54 of 77 in the 56-question run contain `[csci566::`.

Before that can be read as a difference between the two models, one asymmetry had to be
ruled out. The two adapters do not send the schema the same way:

- `GeminiModel` passes `response_json_schema=schema.model_json_schema()` — the full
  pydantic schema, untouched.
- `OpenAIModel` uses strict mode, which refuses that schema, so `_strictify` rewrites it:
  `minLength`, `maxLength`, `minItems` and friends are dropped, `additionalProperties`
  is set false, and optional properties are widened to accept null.

Neither schema says anything about brackets, so in principle the rewrite cannot explain
the inline-marker failure. This run tests that in principle against the data.

## Design

`--schema-transport inline` (added for this experiment) forces the `json_object` path for
the whole run: the **unmodified** schema is stated in the prompt and nothing is rewritten.
Everything else is held fixed — same 8 questions, same model, same POLICY, same budgets,
temperature 0.

Both runs were stopped after 8 questions. Only those 8 are kept here; both arms cover the
same ids, 1.1 through 1.8.

## Result

| | status | submissions | `[csci566::` in answer_text | any bracket | rejection |
|---|---|---|---|---|---|
| strict (control) | 8 error | 21 | **0** | 0 | 21 x inline-marker |
| inline (treatment) | 7 error, 1 abstained | 21 | **0** | 0 | 21 x inline-marker |

The transport did change: first-call prompt tokens went 1807 -> 2275, which is the schema
now occupying the system message, and `null` values appear in the raw replies of the
inline arm because `_drop_nulls` only runs on the strict path.

**The rewrite is not the cause.** Handed the same schema Gemini gets, with every
constraint intact, gpt-4o-mini still never writes an inline marker. The 0% in the
167-question baseline is a property of the model under this policy, not an artifact of
the adapter.

## What this does not say

It does not say gpt-4o-mini cannot answer these questions — closed-book it scores 79.6%
on the same bank. It says the model cannot get past this format gate, which requires
reproducing a 69-character id character for character inside brackets and having the set
of all bracketed spans equal the cited set. The gate measures string copying and citation
quality together; the two should be separated before either model's number is read as
evidence about retrieval.
