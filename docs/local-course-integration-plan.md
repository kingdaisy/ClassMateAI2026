# Local course workflow integration

The user authorized downloading the private frontend, connecting the implemented
Part 2 prototype, and adapting the frontend. Routine implementation decisions
continue under that scope; no deployment, remote commits, or web branch.

## Design

Keep the Vite/plain-JavaScript application and its document viewer. Replace the
chat panel's direct provider request with a same-origin `/api/course/question`
request proxied to a loopback FastAPI service in `backend/`.
The service calls `run_course_question` with the same injectable dependencies,
38 fixture pages and JSONL sink. Model keys remain in the backend environment.

The UI shows connection/model mode, fixture coverage, examples, answer/abstention/
error, decision explanation, run ID, validated citations, and expandable supplied
source references. Original source PDFs are served from a manifest allowlist.
Uploaded viewer documents are not ingested into the course workflow.

Alternatives considered: a static mock cannot exercise the real graph; rewriting
the UI in a framework would add migration work. Adapting its existing chat panel
preserves the supplied frontend and directly supports local query entry.

## Execution tasks

1. Import the authenticated source snapshot and configure local Git origin.
2. Write API boundary tests before implementing the FastAPI adapter; validate
   source serving, evidence-based abstention, errors, empty/invalid input and
   secret-free health output. Pin and lock compatible server dependencies.
3. Add a frontend API client and safe result rendering; test fetch errors and
   model statuses using Node's test runner. Connect the existing chat entry point.
4. Add a single local launcher, setup documentation and explicit offline demo.
5. Run backend tests, frontend tests/build, and browser → proxy → API → LangGraph
   → trace/source checks. Verify the live missing-key setup path separately from
   controlled offline results. Keep the original documents/data intact.

## Prototype commit packaging

The backend code, tests, examples, lockfile and prepared text fixtures are bundled
inside this repository. Full PDFs remain optional and ignored. The copied corpus
manifest uses relative PDF paths; COURSE_SLIDES_DIR supports a local source folder.
The separate original workspace backend and prepared pack are unchanged.
