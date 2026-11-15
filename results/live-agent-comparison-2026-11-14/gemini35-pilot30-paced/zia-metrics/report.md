# Results

| condition | model | n | errors | acc (abstain = wrong) | acc (answered) | slide / web / none | citation hit | retrieval hit | wrong abstain | AURC |
|---|---|---|---|---|---|---|---|---|---|---|
| direct-gemini | gemini-3.5-flash-lite | 20 | 0 | 95.0% | 95.0% | 0 / 0 / 0 | — | — | 0.0% | — |
| fixed-workflow | gemini-3.5-flash-lite | 20 | 6 | 25.0% | 100.0% | 5 / 0 / 9 | 66.7% | 45.5% | 72.7% | — |
| course-agent | gemini-3.5-flash-lite | 20 | 9 | 45.0% | 100.0% | 9 / 0 / 2 | 28.6% | 25.0% | 22.2% | — |

## direct-gemini

- wrong abstention (answer is in slides): 0.0% (0/17)
- risk–coverage: no continuous gate score in records (needs evidence_assessment.confidence)
- mean latency: 4658 ms; mean model calls: 1.00

## fixed-workflow

- slide-path accuracy: 100.0% (5/5)
- citation hit: 66.7%, page recall: 66.7% (3 items)
- retrieval hit (gold page among retrieved): 45.5% (11 items)
- wrong abstention (answer is in slides): 72.7% (8/11)
- gate decisions: {'insufficient': 9, 'sufficient': 5}
- errors: {'citation_validation': 5, 'model_error': 1}
- risk–coverage: no continuous gate score in records (needs evidence_assessment.confidence)
- mean latency: 7154 ms; mean model calls: 1.43

| | went slide | went web | abstained |
|---|---|---|---|
| in slides | 3 | 0 | 8 |
| not in slides | 0 | 0 | 0 |

## course-agent

- slide-path accuracy: 100.0% (9/9)
- citation hit: 28.6%, page recall: 21.4% (7 items)
- retrieval hit (gold page among retrieved): 25.0% (8 items)
- wrong abstention (answer is in slides): 22.2% (2/9)
- gate decisions: {'sufficient': 9}
- errors: {'budget_exhausted': 5, 'agent_error': 4}
- risk–coverage: no continuous gate score in records (needs evidence_assessment.confidence)
- mean latency: 21300 ms; mean model calls: 4.27

| | went slide | went web | abstained |
|---|---|---|---|
| in slides | 7 | 0 | 2 |
| not in slides | 0 | 0 | 0 |
