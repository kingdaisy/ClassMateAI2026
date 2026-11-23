# Course12 compact4 NVIDIA efficiency pilot: revised course agent comparison

Same 4 open-ended course questions, public inputs, 3,179-passage corpus and frozen revised agent. Gold/reference answers and rubrics are used only offline.

| Model | Completed | Answered | Abstained | Errors | Missing | Model calls | HTTP 429 | Local quota blocks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| nvidia-minimax-flash | 4/4 | 4 | 0 | 0 | 0 | 14 | 1 | 0 |
| nvidia-bolt | 4/4 | 2 | 0 | 2 | 0 | 30 | 0 | 0 |

These are answer-delivery counts, not independently graded correctness. Required-answer-unit coverage, unsupported claims and prohibited claims remain unrated. Each model folder contains raw traces and a blinded rating sheet/key for independent assessment. Reviewer acceptance is not an independent accuracy score.

Course-only disables web and the calculator under the existing tool-availability setting. Each provider retained one worker, its shared rolling admission state and at most three transport attempts per logical call. Wall times include client pacing and are not isolated inference-speed measurements.

Reproduce with eval/course_dataset_run.py; see docs/agent/COURSE12.md. Runtime source hashes/archive, dataset copy and portable corpus-snapshot reference are in manifest.json. All errors, abstentions and missing cases stay in designated denominators.
