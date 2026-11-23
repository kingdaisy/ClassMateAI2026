# Results

| condition | model | n | errors | acc (abstain = wrong) | acc (answered) | slide / web / mixed / calc / none | citation hit | retrieval hit | wrong abstain | AURC |
|---|---|---|---|---|---|---|---|---|---|---|
| slide-only | gpt-4o-mini | 167 | 136 | 0.0% | — | 0 / 0 / 0 / 0 / 31 | — | 20.0% | 100.0% | — |

## slide-only

- retrieval hit (gold page among retrieved): 20.0% (10 items)
- wrong abstention (answer is in slides): 100.0% (29/29)
- errors: {'budget_exhausted': 125, 'agent_error': 11}
- risk–coverage: no continuous gate score in records (needs evidence_assessment.confidence)
- mean latency: 7287 ms; mean model calls: 4.10

| | none |
|---|---|
| in slides | 29 |
| not in slides | 0 |
