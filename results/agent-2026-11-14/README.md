# Saved implementation/evaluation evidence

- `manifest.json`: exact current source/dependency/material/dataset hashes, remote revisions,
  corpus details, settings, budgets and blocked comparison accounting.
- `attempt-accounting.json`: all eight live-intended smoke invocations, including superseded runs;
  all configuration errors before contacting a model. See the documented two-record raw-trace limitation.
- `development_smoke.jsonl`, `runner-*-smoke.jsonl`, `history/`: current and retained earlier traces.
- `tests.txt`: 118 passing backend/corpus tests. Scripted controller tests are not answer-quality evidence.
- `lint.txt`: targeted source checks.
- `web-read-smoke.json`: successful actual HTTPS body read; no live Tavily search was possible.
- `retrieval-drafts.json`: draft datasets' retrieval-only per-item results and denominators.
- `retrieval-bank167/`: Zia's unchanged retrieval evaluator on 151 eligible questions from the separate bank.
- `gold-evidence-audit.json`: literal normalized-snippet checks, not semantic grading.
- `corpus.db`: exact local SQLite snapshot (ignored by Git).
- `corpus-snapshot.jsonl.gz`: portable export of that snapshot; import instructions are in the report.
- `validation.json`: source/hash/accounting consistency checks.

No completed baseline-versus-agent answer-quality comparison or human semantic ratings exist.
Full report: `../../docs/agent/README.md`. Diagram: `../../docs/agent/architecture.md`.
