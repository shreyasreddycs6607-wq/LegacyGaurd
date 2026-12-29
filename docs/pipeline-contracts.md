# Contracts of the modernization pipeline

The one definition is `engine/pipeline/contracts.py`. These routes are additions; nothing in `contracts.md` changes.

## Shapes both tracks share

| Shape | Made by | Fields |
| --- | --- | --- |
| `BusinessRule` | Person 1 | `rule_id, project_id, source_revision, version, title, business_domain, business_process, description, condition, action, else_action, inputs, outputs, dependencies, source_refs[{file_id, file_name, start_line, end_line}], evidence_status, review_status, review_priority, reviewer_id, reviewed_at` |
| `ApprovedContext` | Person 1 | `project_id, source_revision, analysis_id, domain, risk_assessment, static_analysis, dependencies, business_entities, business_processes, approved_rules, pending_rules, rejected_rules, engineer_corrections, unresolved_dependencies, unsupported_constructs, knowledge_references, review_complete` |
| `RetrievalResult` | Person 1 | `results[{chunk_id, content, document_type, source_refs, retrieval_method, rank, approval_status}], warnings` |
| `Conversion` | Person 2 | `conversion_id, project_id, source_revision, conversion_version, target_language, generated_files, rule_mappings, warnings, unsupported_constructs, knowledge_references` |
| `ParityTest` | Person 2 | `test_id, project_id, source_revision, conversion_id, conversion_version, test_suite_version, business_rule_ids, category, input_data, cobol_execution, python_execution, comparison_status, differences, comparison_policy` |
| `AuditEvent` | both | `event_id, project_id, pipeline_run_id, event_type, actor_id, artifact_type, artifact_id, artifact_version, timestamp, metadata` |

`review_status`: pending, approved, rejected, needs_clarification.
`comparison_status`: passed, failed, compilation_error, runtime_error, timed_out, unsupported, blocked, inconclusive.
Stage status: pending, running, completed, failed, blocked, requires_review, skipped, stale.

## What Person 1's service offers

`engine/pipeline/link.py` answers these from Person 1's workspace. `LG_KNOWLEDGE_MODULE` names another module with a `SERVICE`. A missing method makes its stage `skipped`. A failing one is shown and does not stop the rest.

| Method | Returns |
| --- | --- |
| `index(project)` | `{indexed}` |
| `assess(project)` | `{domain, risk_assessment}` |
| `extract_rules(project)` | list of `BusinessRule` |
| `rules(project_id, source_revision)` | list of `BusinessRule`, with their review |
| `business_model(project)` | `{mermaid}` or `{summary}` |
| `approved_context(project)` | `ApprovedContext` |
| `search(query)` | `RetrievalResult`; the query is `{project_id, source_revision, query, mode, top_k, document_types, approved_only}` |
| `ingest(project_id, item)` | anything; `item` is a verified fix with `document_type: "verified_fix"` |
| `results(project, snapshot)` | nothing; the mappings, test results and accepted fixes that count now |
| `review`, `edit`, `add` | optional; with them the Rules tab can decide on rules |

`project` has `project_id, name, source, files[{file_id, file_name, kind, content}], source_revision`. While the service is connected, its rules are the only ones used. A review on the Rules tab is written to it, or refused when it has no `review`.

## Routes, all under `/api/projects`

`GET /api/system` (added 29 Dec, outside this prefix) returns `{storage, security, limits, domain_model}` for Settings: sizes, counts and switches, never a key or a path.

Errors are `{error, message}` as everywhere else. `actor` is the name of the person, needed for reviews and decisions.

| Method and path | Body | Returns |
| --- | --- | --- |
| `GET /` | | projects, what can run here, whether the knowledge service is connected. Each project also has `updated_at`, `approved` (an approval that still counts), `moved` (something was decided or changed since the run stopped) and `knowledge_project` (added 29 Dec) |
| `POST /` | `{example: "withdraw"}`, `{module}`, `{sample: "banking/LOANELIG"}` or `{source, file_name, copybooks}` | the project |
| `GET /{id}` | | the project with what counts now |
| `POST /{id}/source` | `{source, copybooks, reason, actor}` | the project with a new source revision |
| `POST /{id}/pipeline/start` | `{from_stage, actor}` | `{pipeline_run_id}`; starts or goes on |
| `GET /{id}/pipeline/status`, `POST /{id}/pipeline/cancel` | | stages with status and detail |
| `GET /{id}/rules`, `POST /{id}/rules` | a rule with `source_refs` | rules, `editable`, `knowledge_project`; a written rule is pending |
| `POST /{id}/rules/{rule}/review` | `{status, actor, comment}` | the rule |
| `GET /{id}/context` | | the `ApprovedContext` a conversion gets |
| `POST /{id}/convert` | nothing, `{bundled}` or `{source, parent_version}` | a `Conversion` |
| `GET /{id}/conversions`, `GET /{id}/conversions/{v}/changes?against=` | | versions; a unified difference |
| `POST /{id}/conversions/{v}/decision` | `{accept, actor}` | the version with its state |
| `GET /{id}/tests`, `POST /{id}/tests`, `POST /{id}/tests/generate` | a test; `{use_model}` | the suite |
| `POST /{id}/execute/cobol`, `POST /{id}/execute/python` | `{conversion_version}` | one side's results |
| `GET /{id}/executions` | | earlier runs and the state of both runtimes |
| `POST /{id}/parity/run` | `{conversion_version, policy, again}` | comparison with `metrics` and `ParityTest` rows |
| `GET /{id}/parity/results?version=` | | the newest or a chosen comparison, policies, history |
| `POST /{id}/regression` | | 24 new inputs at most; those that differ join the tests |
| `POST /{id}/diagnose` | `{conversion_version, test_id, use_model}` | failures with evidence and a suspected cause |
| `POST /{id}/regenerate` | `{conversion_version, instructions, test_ids}` | a corrected version, `proposed` |
| `GET /{id}/anomalies` | | unusual runs, or why that cannot be said yet |
| `GET /{id}/traceability?format=json, csv or md` | | the matrix |
| `GET /{id}/approval`, `POST /{id}/approval` | `{decision, actor, comment, acknowledge}` | what blocks, what is open, the decision and whether it still counts |
| `GET /{id}/documentation`, `POST /{id}/documentation/generate`, `GET /{id}/documentation/download?file=` | | seven documents |
| `GET /{id}/export` | | zip with sources, code, documents, tests, matrix and history |
| `GET /{id}/audit?event_type=&actor=&artifact_type=` | | events, newest first |

In `metrics` a percentage is `null` when there is nothing to divide by. A test that crashed, timed out or could not run never counts as a match.

## Sign-in and activity

With sign-in on (the default), every `/api/` route except `GET /api/health`, `/api/session` and `POST /api/accounts` answers 401
`{"error": "sign_in", "message"}` without a session. The session is an HttpOnly cookie that lasts 12 hours. The server replaces
`actor` and `reviewer_id` in a request with the signed-in ID.

| Method | Route | What |
| --- | --- | --- |
| GET | /api/session | `{login, id}`: whether sign-in is on, and who is signed in |
| POST | /api/session | `{id, password}` signs in. 401 when refused; ten wrong tries mean five minutes of waiting |
| DELETE | /api/session | signs out |
| POST | /api/accounts | `{id, password, code}` creates an account with the creation code |
| GET | /api/activity | `{rows: [{seq, at, who, action, place, details, outcome}], more, people, actions, total}`, newest first. Filters: `who, action, text, since, until, before, limit` |
| GET | /api/activity/export | the same filters as an .xlsx file, with the history of every project on a second sheet. `minutes` is the reader's distance from UTC |
