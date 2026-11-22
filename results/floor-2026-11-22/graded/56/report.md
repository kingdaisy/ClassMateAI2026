# Results

> ⚠️ **MOCK DATA — for testing the scripts only. Do not report these numbers.**

| condition | model | n | errors | acc (abstain = wrong) | acc (answered) | slide / web / mixed / calc / none | citation hit | retrieval hit | wrong abstain | AURC |
|---|---|---|---|---|---|---|---|---|---|---|
| slide-only | scripted-offline-not-a-model | 56 | 0 | 21.4% | 21.4% | 56 / 0 / 0 / 0 / 0 | 43.8% | 66.7% | 0.0% | — |

## slide-only

- slide-path accuracy: 21.4% (12/56)
- citation hit: 43.8%, page recall: 31.7% (48 items)
- retrieval hit (gold page among retrieved): 66.7% (48 items)
- wrong abstention (answer is in slides): 0.0% (0/48)
- gate decisions: {'sufficient': 56}
- risk–coverage: no continuous gate score in records (needs evidence_assessment.confidence)
- mean latency: 3 ms; mean model calls: 3.00

| | slide |
|---|---|
| in slides | 48 |
| not in slides | 0 |
