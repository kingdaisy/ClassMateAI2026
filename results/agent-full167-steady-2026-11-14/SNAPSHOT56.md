# Stopped at 56 completed outcomes

The user requested stopping after 56 question outcomes. The request was honored at the durable record boundary; no additional question outcome was added. All evaluation API processes are stopped. There are 111 questions without completed outcomes. The separate billing-retry stage was not run and is paused.

| Metric | Count | Percentage |
|---|---:|---:|
| Correct MCQ answers / all completed outcomes | 23/56 | 41.07% |
| Wrong returned MCQ answers | 1/56 | 1.79% |
| Abstentions | 5/56 | 8.93% |
| Errors | 27/56 | 48.21% |
| Answer coverage | 24/56 | 42.86% |
| Accuracy among returned answers only | 23/24 | 95.83% |

Overall accuracy is correct selected MCQ options divided by all 56 completed outcomes. Errors and abstentions stay in the denominator and receive zero credit. It is not 1 minus abstention rate, and the headline is not answered-only accuracy.

## What citation omission does to scoring

The MCQ metric checks the selected option against the gold letter. It does not independently grade explanation completeness or require every annotated source page to be cited. A correct choice may therefore receive MCQ credit while citing only part of the annotated evidence.

For a hypothetical question with gold source pages P1, P3 and P5, a correct option with P1 and P3 cited has MCQ credit 1, any-gold-page citation hit 1, and gold-page recall 2/3 (66.7%). If all three pages contain separate required facts and the P5 fact is omitted, answer-unit coverage should penalize that omission; the current MCQ letter metric does not do so. The runtime reviewer is instructed to check request coverage and support, but is not an independent gold-rubric assessment.

For this snapshot, 48 questions have annotated course-page labels. Accumulated evidence hit is 21/48 (43.75%), citation hit is 7/48 (14.58%), mean per-question cited-gold-page recall is 10.42%, and micro cited-gold-page recall is 7/84 labels (8.33%). These all-eligible denominators include unanswered/error cases. Other course pages may also support a correct answer, so a missing annotated page does not automatically mean the claim is unsupported.

Independent semantic required-answer-unit coverage and unsupported/prohibited-claim rates remain unrated. The rating sheets are saved under snapshot56-evidence-metrics.

## Candidate references

The original matched 20-question comparison was direct Gemini 19/20 (95%), fixed workflow 5/20 (25%), agent 9/20 (45%). Those baselines were not extended to all 56 questions. Zia's historical GPT-4o-mini result is 133/167 (79.64%), not rerun here; raw historical per-item records were unavailable. Different question subsets and models prevent a matched comparison against the current 56-question result.

## Limitations and accounting

The 56 outcomes retain earlier account/service failures, rejected submissions, abstentions, one wrong returned answer, and one outcome interrupted during the billing stop. They include 10 HTTP 402 responses across nine explicit billing-failed question records plus a separate interrupted question. No billing failures have been reattempted yet. The first 20 used a 16-call ceiling; continuation used six. Thus 41.07% is an operational all-outcome MCQ result, not an isolated estimate of model knowledge.

Terminal error categories: 11 budget exhaustion, 15 generic agent errors, 1 interrupted during the earlier billing stop. Detailed HTTP counts across calls are 8 HTTP 503 and 10 HTTP 402; call counts are not distinct failed-question counts. All raw data remain preserved.

Logical model calls: 185 (including 28 reviewer calls); reported tokens: 514,836, excluding usage unreported by failed calls. No new OpenAI or baseline calls were made during continuation.

Files: snapshot56-analysis.json, snapshot56-bank.json, snapshot56-runs.jsonl, snapshot56-evidence-metrics/, requested-stop-at56.json, progress.json and invocation-journal.jsonl.
