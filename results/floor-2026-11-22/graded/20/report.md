# Results

> ⚠️ **MOCK DATA — for testing the scripts only. Do not report these numbers.**

| condition | model | n | errors | acc (abstain = wrong) | acc (answered) | slide / web / mixed / calc / none | citation hit | retrieval hit | wrong abstain | AURC |
|---|---|---|---|---|---|---|---|---|---|---|
| slide-only | scripted-offline-not-a-model | 20 | 0 | 10.0% | 10.0% | 20 / 0 / 0 / 0 / 0 | 29.4% | 52.9% | 0.0% | — |

## slide-only

- slide-path accuracy: 10.0% (2/20)
- citation hit: 29.4%, page recall: 20.6% (17 items)
- retrieval hit (gold page among retrieved): 52.9% (17 items)
- wrong abstention (answer is in slides): 0.0% (0/17)
- gate decisions: {'sufficient': 20}
- risk–coverage: no continuous gate score in records (needs evidence_assessment.confidence)
- mean latency: 3 ms; mean model calls: 3.00

| | slide |
|---|---|
| in slides | 17 |
| not in slides | 0 |
