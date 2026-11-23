# course12: revised course agent, Gemini versus NVIDIA Super

Same 12 open-ended course questions, public inputs, 3,179-passage corpus and frozen revised agent. Gold/reference answers and rubrics are used only offline.

| Model | Completed | Answered | Abstained | Errors | Missing | Model calls | HTTP 429 | Local quota blocks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| gemini35 | 12/12 | 12 | 0 | 0 | 0 | 40 | 0 | 0 |
| nvidia-super | 12/12 | 12 | 0 | 0 | 0 | 37 | 0 | 0 |

These are answer-delivery counts, not independently graded correctness. Required-answer-unit coverage, unsupported claims and prohibited claims remain unrated. Each model folder contains raw traces and a blinded rating sheet/key for independent assessment. Reviewer acceptance is not an independent accuracy score.

Course-only disables web and the calculator under the existing tool-availability setting. Each provider retained one worker, its shared rolling admission state and at most three transport attempts per logical call. Wall times include client pacing and are not isolated inference-speed measurements.

Reproduce with eval/course_dataset_run.py; see docs/agent/COURSE12.md. Runtime source hashes/archive, dataset copy and portable corpus-snapshot reference are in manifest.json. All errors, abstentions and missing cases stay in designated denominators.

[Complete returned answers](answers.md) · [Combined blinded rating sheet](ratings-combined/rating_sheet.csv) · [Separate rating key](ratings-combined/rating_key.csv)

Resource measurements (reported tokens may omit failed-request usage):

| Model | Requests sent | Reported tokens | Mean API seconds/request | Client wait seconds | Total wall seconds |
|---|---:|---:|---:|---:|---:|
| gemini35 | 41 | 111609 | 2.32 | 157.0 | 253.3 |
| nvidia-super | 37 | 149316 | 7.48 | 648.7 | 925.5 |

The admission audit verified the shared limiter path, all 24 unique outcomes, matching source/corpus hashes, and client rolling request/token counts within the configured ceilings. Gemini recovered one HTTP 503 within the existing retry cap. Neither provider recorded HTTP 429 or a local quota block. See [audit.json](audit.json).
