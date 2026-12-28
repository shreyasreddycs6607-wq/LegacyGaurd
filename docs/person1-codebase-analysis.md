# Knowledge integration survey

Started from ba5d7fc on fix/workflow-and-io-faults. The checkout also contains untracked data and test_files. Leave both out of the branch.

## Current system

* React 19, TypeScript, Vite, npm, Tailwind, Monaco and React Router. App.tsx owns navigation, store.tsx holds module/job state, api.ts uses fetch with VITE_API_BASE and optional fixtures. ProgramMap and Trace provide custom visualizations. No standalone graph or ML library in the manifests.
* FastAPI in api/main.py serves REST and the built SPA. No user authentication layer found. engine/db.py owns SQLite via sqlite3, additive schema, module and job records. Files and replay cache also live on disk. Python 3.12 via pip, WSL GnuCOBOL locally, Docker, Compose, Render and GitHub Actions for deployment and checks.
* POST /api/modules takes source and copybooks, registers by program ID, checks compilation and harness support. Source feeds runner/branches.py and engine/analyze.py. Gemini explains parser evidence. Generate, review, trace, parity, mutation, reports and portfolio already exist. Separate /api/translate jobs support multiple languages. Preserve these flows and GnuCOBOL as oracle. Existing chat and CobolBot prompts lack a versioned engineer approval index. Providers include Gemini, Ollama and optional OpenAI input generation.
* Fixed columns and line-based branches need preprocessing for free format and inline verbs. Module IDs can outlive changed source. Legacy parity lacks the revision and rule-version mapping needed for reliable prioritization. No canonical Person 2 adapter, feedback dataset or trained domain model found.

## Proposed changes

Keep integration to api/main.py router registration, web/src/App.tsx route/link and exporting the web transport. Add engine/knowledge, api/knowledge.py, web/src/knowledge, docs and tests. Use db.conn and an additive migration. Use local sparse vectors and BM25 with no required package changes. Keep review state scoped to project and content revision. Provide typed integration points for audit, conversion, parity and verified documents. Reviewer IDs are self-reported until shared authentication exists.

## Baseline

55 Vitest checks passed. oxlint completed with existing React warnings and production build passed with bundle warning. Started full pytest before implementation in /home/legacyguard/lg-venv on WSL. See companion handoff for final counts.

## Test environments and integration evidence

* Initial WSL run in the Windows-mounted checkout finished with 671 passed, 27 skipped and 1 failure. tests/test_io_fault.py::test_the_loop_covers_everything_but_dead_code_without_a_model observed two Gemini calls in job accounting where zero were expected.
* First isolated post-change run under root had 679 passed, 27 skipped and one failure in test_upload_of_a_batch_program_with_its_copybook_runs. The guest could not load MINE01 in the private temporary tree. No guest or harness safeguards were changed.
* Full suite in a separate fresh Linux copy as the legacyguard WSL user, with no local .env, passed 680 with 29 skips in 228.67 seconds. This run included the first ten knowledge tests. Three additional targeted tests cover labeled evaluation, audit delivery retry and multi-program risk/cycles. All 13 knowledge tests passed together. No live Gemini request or Person 2 deployment was needed to verify these tests.
* Final web checks passed 55 Vitest tests, production build and lint. Existing lint warnings and the bundle-size warning remain. Browser smoke test used an isolated database. Uploaded both fixture files, inspected the decision, corrected BR-002, approved version 2 and reloaded. Approved-only hybrid search returned the correction first with the expected lines 10–15. No demo approval was inserted in the shared database.
* Final in-place WSL compatibility run after formatting passed all 36 tests in tests/test_knowledge.py and tests/test_api.py in 91.95 seconds.
