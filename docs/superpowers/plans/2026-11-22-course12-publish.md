# Course12 comparison and publication

User authorization: run course12 on the two working APIs within configured request limits,
append fixes/results as our branch on Gia's latest branch, and push for teammate review.

Base: Gia `5c026bd`; branch `feat/fixed-agent-course12-gemini-nvidia` in a clean managed worktree.
Original dirty feature checkout is preserved. Existing shared admission state and local
credential file are referenced at execution time, not copied or committed.

- [x] Port fixed agent/provider adapters and focused tests; preserve Gia CLI/offline behavior.
- [x] Write open-ended runner regressions and observe failures before implementation.
- [x] Implement frozen public inputs, source/corpus hashes, safe resume and portable corpus rebuild.
- [x] Complete independent code review and address substantive issues before freezing the run.
- [x] Run 12 designated questions per model with one worker/provider, original rate ceilings,
  bounded transport attempts and explicit failure/missing accounting.
- [x] Generate reports and blinded assessment sheets. Leave semantic scores unrated.
- [x] Verify source/corpus identity, tests, admission records and committed artifact contents.
- [ ] Commit on top of Gia and push the new branch; verify remote SHA and provide teammate links.

Tests after initial port: 155 passed. Additional corpus-rebuild and empty-report regressions
were added before freezing; the empty-report regression failed before its fix.

Review focus: quota history must not reset; missing cases must not disappear; open inputs must
not receive gold/IDs or MCQ templates; portable reconstruction must match; no credential files
or unrelated old experiment files in the commit. Source changes after freeze require a
separate experiment rather than mixing runtime versions in one result set.

Independent review found three substantive gaps: admission path not pinned on resume,
synthetic interrupted traces losing prior calls, and deadlines dropping earlier attempts.
All three received failing regression tests before their fixes. Final pre-run suite: 160 passed.
Portable reconstruction from the already-tracked corpus export matched all passage fields.

Both models completed and returned answers for all 12 designated cases. No format/reviewer
rejections, HTTP 429s, local quota blocks or terminal errors occurred. Gemini recovered one
HTTP 503 within the retry cap. The run audit verified exact source/corpus identity, preserved
admission paths, all 24 outcomes and client rolling counts within configured ceilings.
The comparison measures delivery and evidence locations; semantic answer quality is unrated.
