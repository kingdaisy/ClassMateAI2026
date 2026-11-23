# ClassMateAI — local CSCI 566 prototype

A local course-question interface connected to the Part 2 Python/LangGraph
workflow. Enter a question, inspect the answer or abstention, open source pages,
and see the evidence decision and saved run ID.

## Revised agent and course12 API comparison

This branch builds on Gia's `gia/eval-mixed-path-and-routing`, retaining her evaluation
tools and adding the fixed submission/reviewer protocol plus shared provider rate limits.
See [the course12 comparison report](results/dataset-runs/2026-11-22-course12/report.md)
for Gemini 3.5 Flash Lite and NVIDIA Super, and
[the implementation/reproduction guide](docs/agent/COURSE12.md) for code, raw answers,
request accounting and independent rating materials. Open-ended correctness remains
unrated until independent assessment; answer delivery is reported separately.

## Run

Prerequisites: Node.js/npm, Python 3.11+, and uv.

```bash
npm ci --ignore-scripts
./start-local.sh
```

Open http://127.0.0.1:3000. The launcher builds the frontend, syncs the locked
Python environment in `backend/`, and serves the UI and API from one loopback
process. It replaces only a previously recorded instance of this same local app.
`Ctrl-C` stops the server. Set `COURSE_PORT` to use another port.

For live Gemini, export `GEMINI_API_KEY` in that terminal, or copy
`backend/.env.example` to `backend/.env` and enter the key locally. The web default
is `gemini-3.5-flash-lite`; set `GEMINI_MODEL` to change it. Restart after changing
backend configuration. The course chat never uses or stores a provider key in
the browser. Original provider settings apply only to the retained document tools.

Without credentials:

```bash
./start-local.sh --offline
```

This is a clearly labeled engineering demo using a scripted sufficient decision
and the real gradient-clipping page. It returns source excerpts regardless of
semantic question fit. It does not demonstrate live model grounding. Live API
failures never silently fall back to this mode.

## Questions supported by the prepared context

- What is ReLU?
- What is gradient clipping, and which problem does it address?
- For a 7×7×3 input, eight 3×3 convolution filters, stride 1 and padding 1,
  what are the output shape and parameter count including biases?
- Does an LSTM forget-gate value near one retain or discard old memory?
- With inverted dropout, activation 2 and keep probability 0.5, what values
  can occur in training and what happens at evaluation?

## Context and sources

The runtime supplies 38 selected source pages from six decks, not the entire
1,555-page corpus. Related-but-incomplete evidence can cause abstention. The UI
shows the gap and an expandable list of supplied evidence; supplied context is
distinct from validated answer citations. Each question is independent.

The prepared pack includes 18 development questions (14 intended answerable and
4 abstention probes). It is assistant-authored material requiring teammate review,
not a held-out benchmark. The runtime never receives reference answers or gold
labels. Oracle-evidence CLI runs are explicitly labeled and do not evaluate search.

Full PDFs are optional and excluded from Git. Put them in `data/slides/` or set
`COURSE_SLIDES_DIR` in `backend/.env` to their directory to enable PDF page links.
See `data/slides/README.md`. The original viewer, translation and recording tools
are retained; uploading a document does not ingest it into the course workflow.

## Project structure

```text
src/course-chat.js            course chat UI and source library
src/course-client.js          local API client and escaped result rendering
src/course.css                additions to the original frontend styling
backend/course_workflow/      graph, models, contracts, API, CLI, trace recording
backend/tests/                offline workflow, service, CLI and HTTP checks
backend/examples/             runnable engineering examples
data/evaluation/              prepared source-text fixtures and development pack
data/slides/                  optional original PDFs (ignored)
start-local.sh                one-process local launcher
```

Part 1's real retriever is still an injectable adapter. This prototype adds no
SQLite schema, general-knowledge/web branch, deployment, or multi-agent system.
See `backend/README.md` for the backend contract and modes.

## Verify

```bash
npm test
npm run build
cd backend
uv sync --locked
uv run pytest -q
uv run ruff check .
uv lock --check
```

Browser checks exercised the real HTTP → LangGraph → JSONL path with explicitly
offline models. A successful authenticated live answer is not claimed by those
checks. The optional Whisper bundle is dynamically loaded and produces a build
size advisory; it is not needed for course queries.

This private repository was initially imported through an authenticated GitHub
source archive because command-line/connector authentication was unavailable.
See `LOCAL_SOURCE.md` for provenance. The original frontend documentation is
preserved in `docs/UPSTREAM_README.md`.
