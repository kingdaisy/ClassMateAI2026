# gpt-4o-mini baseline, 167 questions — 2026-11-22

The agent on its own policy and its own acceptance rule, with the model
service swapped for gpt-4o-mini. Nothing about the agent was changed, so this
is the archived condition with a different provider. See `manifest.json` for the
one caveat: the agent.py that ran carried three diagnostic flags, all at their
defaults here, that this branch deliberately leaves out.

It answers **0 of 167**.

| | gpt-4o-mini 167 | gemini 20 | gemini 56 |
|---|---:|---:|---:|
| answered | **0** | 9 (45%) | 24 (43%) |
| budget_exhausted | 125 (75%) | 5 (25%) | 11 (20%) |
| abstained | 31 (19%) | 2 (10%) | 5 (9%) |
| agent_error | 11 (7%) | 4 (20%) | 15 (27%) |
| submissions reaching the validator | 317 | 34 | 77 |
| … rejected on inline markers | **317 (100%)** | 14 (41%) | 27 (35%) |
| … rejected on verbatim claim text | 248 (78%) | 12 (35%) | 22 (29%) |
| submissions reaching the reviewer | **0** | 9 | 25 |

## What it settles

**The Gemini project's depleted credits were not the cause.** Service
errors fall from 27% to 7% on a provider with quota to spare, and the
agent still answers nothing. Whatever is stopping it is in the submission
path, not the billing.

**The two models are not equally bad at this protocol, and the gap runs
the other way.** gpt-4o-mini never once wrote an inline `[passage_id]` —
317 submissions, no exceptions — where Gemini manages it 59% of the time.
An earlier reading of this, that both vendors fail the same way, was
wrong: it compared a count from the archived report against a count
computed here by different code. Both columns above come from one
function.

**19% of questions abstain for a reason that is a flag bug.** Every one
of the 31 abstentions names the disabled calculator. `agent.py` exposed
the calculator under `web_enabled`, so `--course-only` switched off
arithmetic; `--calculator` now sets it independently.

**The acceptance rule could not be measured here.** No submission in 167
questions survived the format checks, so the four-way `and` over the
reviewer's booleans never ran. The defect in it is real — question 1.2
showed it on 2026-11-22 — but it sits behind the format layer, and the
format layer has to be fixed before it can be seen at all.

## Caveat that belongs with these numbers

16 of 333 submissions failed pydantic before reaching the validator, all
of them with an empty `cited_passage_ids`. OpenAI's strict mode does not
accept `minItems`, so `_strictify` drops it and the server no longer
refuses an empty array; the constraint still holds in pydantic, one layer
later. Gemini's native schema kept it, which is why its runs show none of
these. The two columns are therefore not comparable on this row, and the
recovery behaviour differs too: of the questions where an empty-citation
submission appeared, Gemini recovered on a later attempt in 4 of 8, this
run in 0 of 4. A schema error says "Invalid action JSON/schema"; the
reviewer says which claim lacks support. Stopping a bad submission
earlier is not the same as helping the model fix it.

## Reproducing

`manifest.json` pins the sha256 of every source file this run used, and
the commit that adds this directory contains those exact files.
`corpus/course.db` is rebuilt from
`results/agent-2026-11-14/corpus-snapshot.jsonl.gz` with the
`schema_from`/`build` helpers in `eval/remeasure.py` (3,179 passages).
