# Retrieval-only floor — 2026-11-22

The agent loop driven by a scripted stand-in with no model service.
Everything else is unchanged: real BM25 retrieval over the 3,179-passage
index, the real citation validator, the real budgets. Only the two steps
where the model decides are replaced:

    step 2  which tool next   ->  no evidence yet? search_course(question)
                                  otherwise       submit_answer(first passage)
    step 4  is the evidence
            sufficient?       ->  always "yes"

It never reads the question and never reads the evidence it cites, so it
is NOT a measurement of anything the system can do. It is a floor: a
point with zero judgement in it, against which the loop's contribution
can be read.

Marked three ways so it cannot be reported as a result:
  - model_identifier = "scripted-offline-not-a-model"
  - a stderr banner on every run
  - the answer text says so itself
adapters.py flags such records mock=True and grade.py prints a warning.

## Reproduce

    python3 eval/run_system.py eval/permuted_bank.json out.jsonl \
        --system agent --course-only --model fake --db <course.db>

The index is rebuilt from results/agent-2026-11-14/corpus-snapshot.jsonl.gz
using the build/schema_from helpers in eval/remeasure.py (3,179 passages:
2,967 slide, 192 note, 20 syllabus). course.db itself is not committed.

## Results

| question set | n | answered | acc_all | citation hit | retrieval hit |
|---|---:|---:|---:|---:|---:|
| permuted_bank (full) | 167 | 167 | 22.2% (37/167) | 28.5% (43/151) | 51.0% (77/151) |
| snapshot56           |  56 |  56 | 21.4% (12/56)  | 43.8% (21/48)  | 66.7% (32/48)  |
| pilot30 matched 20   |  20 |  20 | 10.0% (2/20)   | 29.4% (5/17)   | 52.9% (9/17)   |

0 errors and 0 abstentions everywhere, so acc_all == acc_answered.
22.2% on the full bank sits on the 25% chance line for four options.

## Matched to the agent

Headline rates are not comparable across conditions: each is computed over
the questions that condition finished. Restricted to questions where both
produced a scoreable result:

| set | metric | n | course-agent | floor |
|---|---|---:|---:|---:|
| snapshot56 | citation hit  | 18 | 7/18  | 5/18  |
| snapshot56 | retrieval hit | 34 | 21/34 | 21/34 |
| pilot30-20 | citation hit  |  6 | 2/6   | 0/6   |
| pilot30-20 | retrieval hit | 14 | 6/14  | 7/14  |

The 20 questions are a subset of the 56, so these are not independent.

## Files

    floor167.jsonl  floor56.jsonl  floor20.jsonl   raw run records
    graded/167/  graded/56/  graded/20/            grade.py output
