# Which bank questions need arithmetic — 2026-11-24

## Why this list exists

`--course-only` switches off the calculator along with the web, because
`agent.py` exposes both under `config.web_enabled`. In the 167-question
gpt-4o-mini baseline the agent abstained on 31 questions, and all 31 said the
same thing: it could not do the arithmetic because the tool was disabled.

Those abstentions are not a failure of the model. They are correct behaviour
for a question that cannot be answered without computing, under a policy that
also forbids answering from memory. The run's headline accuracy therefore mixes
two different things: questions the agent got wrong, and questions the
condition made unanswerable.

This file separates them, so either can be reported on its own denominator.

## What counts as computational

A question is computational when the answer must be computed from numbers given
in the stem — precision and recall from a confusion matrix, a parameter count, a
single SGD step, a BatchNorm output, an LSTM cell update. Reading a slide is not
enough.

The rule, applied to all 167:

- the stem contains a digit, and
- the question offers at least 3 options, and
- at least 75% of the options are numeric-dominated (digits >= letters)

55 questions match. One more is added by hand, with its reason recorded in the
file: 1.12 asks for precision and recall but writes its options as
"Precision 0.75, recall 0.60", so letters outnumber digits and the rule misses it.

**56 of 167, 33.5%.** All 31 of the 2026-11-22 abstentions are in the set.

The rule is deliberately mechanical and every selected question carries its stem
in `computational.json`, so the classification can be checked by reading it
rather than trusting it.

## How to use it

Two denominators, both reported:

- **111 non-computational questions** — answerable under `--course-only` as it
  stands. Accuracy here measures the agent.
- **56 computational questions** — not answerable while the calculator is off.
  Report separately, and say which condition produced the number.

## What this list does not establish

That the agent would get these 56 right with the calculator enabled. Nothing
here measures that; it only marks which questions the current condition rules
out. Settling it takes a run with the calculator on, which is a two-line change
in `agent.py` (the `available` dict and the tool-blocking branch) and is not
made here.
