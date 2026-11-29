# ClassMateAI — local CSCI 566 prototype

A local course-question interface connected to the Part 2 Python/LangGraph
workflow. Enter a question, inspect the answer or abstention, open source pages,
and see the evidence decision and saved run ID.

## Answer verifier pipelines

The tool-agent CLI and `eval/run_system.py --system agent` select one verifier per run.
DeepEval is the default. Pass `--answer-verifier minicheck` for local inference.
The web interface uses the separate baseline workflow.

```mermaid
flowchart TD
    A[Agent collects evidence and submits a candidate] --> S{Validate citations and selected option}
    S -->|invalid| F[Return feedback to the agent]
    S -->|valid| V{Selected verifier}
    V -->|minicheck| M[Score each submitted claim against its own cited passages]
    M --> N[Check parseable equations and the selected option]
    V -->|deepeval| D[Extract facts from the pooled cited evidence]
    D --> C[Extract claims from the full answer and selected option text]
    C --> J[Judge each claim against the extracted facts]
    N --> P{Verifier passes?}
    J --> P
    P -->|yes| R{Shared reviewer approves coverage and evidence?}
    P -->|no| F
    R -->|no| F
    R -->|yes| O[Return the cited answer]
    F -->|revise or gather evidence within budget| A
    F -->|insufficient evidence| X[Abstain]
```

**MiniCheck** builds the displayed answer from ordered claims and their citations.
The local Flan-T5-Large model scores each claim using only its cited passages.
Each score must reach the fixed threshold of `0.5`. The controller also recomputes standalone
arithmetic equations and checks the selected option on multiple-choice questions.
A correct derivation can still be rejected when the cited slide uses different numbers.
[MiniCheck implementation](backend/course_workflow/minicheck_verifier.py)

**DeepEval** uses the built-in `FaithfulnessMetric`. The configured agent model normally makes
three calls to extract source facts, extract answer claims and judge their support.
At the default `--faithfulness-threshold 1.0`, every extracted claim must receive `yes`.
Empty facts or claims fail the check. Pooling citations supports cross-page explanations,
but a claim can pass even when its inline citation points to the wrong page.
[DeepEval implementation](backend/course_workflow/verification.py)

Both paths record each attempt in `answer_verifications`. The final reviewer compares the
candidate with the original question and checks other collected evidence for contradictions.
`--answer-verifier legacy` runs the reviewer alone for comparison.
[Agent controller](backend/course_workflow/agent.py)

### Run the tool agent

From the repository root on Linux, macOS or WSL, set `GEMINI_API_KEY` or use
`--provider groq` with `GROQ_API_KEY`. Supply an indexed course database.
[Course database setup](docs/agent/README.md#reproduce)

```bash
uv sync --project backend --locked
backend/.venv/bin/python -m course_workflow.agent_cli "What does gradient clipping do?" \
  --db /path/to/course.db --course-only --answer-verifier deepeval
```

For MiniCheck, install the optional packages into the same environment, download the pinned
weights once, and run the command above with `--answer-verifier minicheck`.

```bash
uv pip install --python backend/.venv/bin/python -r backend/requirements-minicheck.txt
backend/.venv/bin/python -c "from huggingface_hub import snapshot_download; snapshot_download('lytang/MiniCheck-Flan-T5-Large', revision='96eafd01cee2d16cf81aaa2fb226b14f422a37b3', local_dir='output/minicheck-flan', allow_patterns=['*.json', 'spiece.model', 'pytorch_model.bin'])"
```

To compare decisions on the same candidate answers and evidence, use the
[12 diagnostic cases](results/minicheck-vs-deepeval/cases.json) with the
[verifier replay script](eval/replay_verifiers.py).

中文说明包括[两条验证流程](docs/agent/minicheck.md)、[DeepEval 配置与日志](docs/agent/answer-verifier.md)、[Groq 配置](docs/agent/groq.md)和[逐例对照结果](results/minicheck-vs-deepeval/REPORT.zh.md)。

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
