# Part 2 course workflow

Python/LangGraph backend for the ClassMateAI local prototype. The Vite frontend,
backend, dependency locks, and prepared evaluation pack are in the same repository.

From the repository root, run `./start-local.sh` for live Gemini or
`./start-local.sh --offline` for the explicitly scripted source-excerpt demo.
The app listens on http://127.0.0.1:3000. `COURSE_PORT` selects another local port.

For live mode, export `GEMINI_API_KEY` in that terminal, or copy `.env.example` to
`.env` here and enter the key locally. `GEMINI_MODEL` selects a model; the default
web model is `gemini-3.5-flash-lite`. Keys never enter the course-chat browser
request, traces, or source control. SDK retries are disabled; the adapter makes
at most three attempts for HTTP 500/502/503/504, with waits of 1 and 2 seconds.
Malformed structured responses get at most one independent repair attempt.

## Commands

```bash
uv sync --locked
uv run pytest -q
uv run ruff check .
uv run course-question chat
uv run course-question batch --model fake --evidence-mode oracle
```

The importable entry point is `course_workflow.run_course_question`. The API is
created by `course_workflow.api.create_app`; OpenAPI documentation is `/api/docs`.
HTTP questions enter the same retrieve → assess → answer/abstain → record graph
as the CLI. JSONL web records are written to `runs/web_runs.jsonl` (ignored).

## Scope and integration

The prepared pack is `../data/evaluation/course_path_dev_v1`: 38 real extracted
source pages and 18 assistant-authored development questions. It is not a held-out
benchmark or full-corpus retrieval. No gold answers or labels are passed to the
runtime workflow. Oracle selection exists only for explicitly chosen development
CLI runs. Fake models exercise engineering paths and do not assess grounding.

Evidence assessment requires support for the substantive information requested.
Generation uses only selected evidence; Python validates citation identities and
inline markers. Citation-ID validation does not establish semantic entailment.
Insufficient/conflicting evidence abstains; transport, schema, citation and logging
failures return categorized errors. HTTP abstentions expose the evidence gap and
the supplied pages separately from actual answer citations.

Part 1 still needs to implement the injected `retrieve(question, corpus_id, limit)`
adapter returning `Passage` objects. There is no SQLite schema, web branch, source
router, or conversational memory in this prototype. Viewer uploads are not added
to the course context. Full source PDFs are optional: use `../data/slides/` or set
`COURSE_SLIDES_DIR` in `.env`. Without them, source excerpts still work and PDF
links return a clear unavailable-source response.
