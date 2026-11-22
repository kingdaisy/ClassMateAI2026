# Results

> ⚠️ **MOCK DATA — for testing the scripts only. Do not report these numbers.**

| condition | model | n | errors | acc (abstain = wrong) | acc (answered) | slide / web / mixed / calc / none | citation hit | retrieval hit | wrong abstain | AURC |
|---|---|---|---|---|---|---|---|---|---|---|
| slide-only | scripted-offline-not-a-model | 167 | 0 | 22.2% | 22.2% | 167 / 0 / 0 / 0 / 0 | 28.5% | 51.0% | 0.0% | — |

## slide-only

- slide-path accuracy: 22.2% (37/167)
- citation hit: 28.5%, page recall: 20.9% (151 items)
- retrieval hit (gold page among retrieved): 51.0% (151 items)
- wrong abstention (answer is in slides): 0.0% (0/151)
- gate decisions: {'sufficient': 167}
- risk–coverage: no continuous gate score in records (needs evidence_assessment.confidence)
- mean latency: 3 ms; mean model calls: 3.00

| | slide |
|---|---|
| in slides | 151 |
| not in slides | 0 |
