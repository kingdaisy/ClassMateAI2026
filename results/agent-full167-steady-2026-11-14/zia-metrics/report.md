# Results

| condition | model | n | errors | acc (abstain = wrong) | acc (answered) | slide / web / none | citation hit | retrieval hit | wrong abstain | AURC |
|---|---|---|---|---|---|---|---|---|---|---|
| course-agent | gemini-3.5-flash-lite | 56 | 27 | 41.1% | 95.8% | 24 / 0 / 5 | 36.8% | 55.0% | 20.8% | — |

## course-agent

- slide-path accuracy: 95.8% (23/24)
- citation hit: 36.8%, page recall: 26.3% (19 items)
- retrieval hit (gold page among retrieved): 55.0% (20 items)
- wrong abstention (answer is in slides): 20.8% (5/24)
- gate decisions: {'sufficient': 24}
- errors: {'budget_exhausted': 11, 'agent_error': 15, 'interrupted_by_user': 1}
- risk–coverage: no continuous gate score in records (needs evidence_assessment.confidence)
- mean latency: 27955 ms; mean model calls: 3.72

| | went slide | went web | abstained |
|---|---|---|---|
| in slides | 19 | 0 | 5 |
| not in slides | 0 | 0 | 0 |
