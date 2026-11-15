# Integration provenance — November 14, 2026

Work is confined to `ClassMateAI2026-agent-2026-11-14` on `feat/tool-agent-2026-11-14`.
The existing prototype remains the base, `771a599`, and its graph remains selectable.
No push, deployment, changes to other checkouts, or online report edits were performed.

A first `git fetch origin` failed because the checkout had no HTTPS credential helper.
A second fetch used the already signed-in GitHub CLI as a temporary credential helper
(`git -c credential.helper='!gh auth git-credential' fetch origin`) and succeeded.
No Git authentication configuration was changed. All remote heads matched the request:

| Source | Revision | Reused content |
|---|---|---|
| prototype/course-qa-v1 | 771a599 | Existing backend, contracts, Gemini adapter, API, frontend, tests, OCR-capable corpus |
| main | 83814cb | Current `materials/slides`; two PDF contents differ from prototype |
| eval | 6aa72ed | `eval/` framework, question banks, CorpusDBRetriever, graders; root `run_retrieval.py` |
| testing-data | 6c3bdcb | Three draft JSON datasets under `data/evaluation/csci566_pilot_v1` |

These are selective file imports, not branch merges: unrelated frontend history and older
slide editions from `eval` were not adopted. The imported `CorpusDBRetriever` was extended
with document inventory and complete extracted-page reads; its search mapping is retained.
The runner and adapter were extended, and new draft dataset/scoring/comparison modules added.
Original `grade.py`, `grade_open.py`, and `run_retrieval.py` metric definitions are unchanged.

New work: `backend/course_workflow/agent.py`, `agent_tools.py`, `agent_cli.py`, two agent test
modules, `eval/datasets.py`, `grade_agent.py`, `compare_agent.py`, `retrieval_drafts.py`, and
this documentation. Existing baseline gains optional result `choice` and `path` fields;
its graph and evidence gate are unchanged. The model adapter propagates caller timeouts.
Dependencies used for the new HTTP client and corpus tests are pinned in `backend/uv.lock`.

The Overleaf URL could not be read through the available web access. The priorities supplied
in the request were used; the online report was not modified. Earlier proposal files were
not copied into the implementation.

The result manifest records full remote revisions, runtime/evaluation source hashes, PDF/text
hashes, the corpus hash, generation settings, budgets, dataset hashes and designated counts.
The implementation is left as reviewable local changes, not represented by the base commit
alone. See the manifest's source hashes to identify the exact evaluated files.
