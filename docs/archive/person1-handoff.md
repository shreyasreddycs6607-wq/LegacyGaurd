# Knowledge workspace and Person 2 handoff

Branch `feature/knowledge-intelligence` starts at ba5d7fc. See [survey](person1-codebase-analysis.md) for baseline and architecture.

## Start locally

Use the existing environment. In WSL, from the repository root, use the normal project user with GnuCOBOL installed.

```sh
source ~/lg-venv/bin/activate
python -m pip install -r requirements.txt
bash scripts/run_api.sh
```

In a second terminal run `cd web`, then `npm ci` if dependencies are absent, then `npm run dev`. Open [Knowledge](http://localhost:5173/knowledge). Use live API mode. VITE_API_BASE defaults to http://localhost:8000. No new required packages, lockfile changes, keys or infrastructure. The existing Gemini configuration is optional for bundled sample explanations. Set LG_DOMAIN_MODEL to a trained JSON path before starting the server to use local classification.

The first knowledge request applies engine/knowledge/migration.sql through engine.db.conn. New SQLite tables ki_state, ki_chunks and ki_events store current state, revision-scoped chunks and version history with pending delivery. Back up data/legacyguard.db before deployment. History contains complete source and feedback. Restrict DB access, exports and audit delivery to trusted users. The project ID scopes data but provides no access control. The current app has no login. Reviewer IDs are self-reported.

## Evaluator walkthrough

1. In Knowledge set project ID WITHDRAW, enter a reviewer ID and select **both** files in tests/fixtures/withdrawal. Choose Analyze files. This upload is for static analysis and does not register an executable harness.
2. Inspect Banking, method, risk contributions and source metrics. In Dependencies filter COPIES and inspect BANKREC. Choose a variable to inspect inferred reads and writes.
3. In Search lab compare ACCOUNT-BALANCE, then deduct. Compare exact tokens with the local synonym mapping for subtract. Check each citation.
4. Open Business model. Inspect CHECK-FUNDS, both outcome paths and the data dictionary. Export the Mermaid decisions. Open BR-002 and inspect WITHDRAW.cbl lines 10–15.
5. Clarify the description to include the equality case, supply a reason and save a new version. Inspect history. It is pending. Enter a new reason and approve. Review BR-001 separately, including its enclosing condition. Add a scenario for equal balances. A scenario is a review note, not an executed test.
6. Refresh, choose Open saved and check approvals. Search for equality with Approved only. Ask why BR-002 was modified. Export context for Person 2. Use approved_rules for conversion. Pending and rejected sections are diagnostic.
7. Edit an approved rule. Verify removal from approved search until the new version is approved. Replacing a source file starts a new review for the entire project. Export feedback for previous versions.
8. For optional model explanations, use the current bundled module ID and no selected files. Analyze, then choose Explain sample with Gemini. Up to ten eligible rules per request. The server compares every file to bundled source and sends only parser evidence and bundled retrieval hits. Errors leave static descriptions intact. Model text is inferred and requires review.

Independent fixture check in WSL:

```sh
cobc -x -I tests/fixtures/withdrawal -o /tmp/lg-withdraw tests/fixtures/withdrawal/WITHDRAW.cbl
printf '100\n40\n' | /tmp/lg-withdraw
printf '40\n100\n' | /tmp/lg-withdraw
```

Observed 00000060 SUCCESS and 00000040 INSUFFICIENT FUNDS. These are original COBOL runs. Parity still requires the shared conversion pipeline.

## Project API

Prefix every path with `/api/projects/{project_id}`. See [FastAPI schemas](http://localhost:8000/docs) for complete fields. Use the existing module ID where applicable. The project ID is supplied in the path only. Pass the returned source_revision with every write after analyze. A stale revision or version gives HTTP 409.

| Method and path | Request and result |
| --- | --- |
| POST /analyze | JSON files map of file names to source text, optional reviewer_id. Empty body object loads the registered module and referenced copybooks. Returns analysis, rules, files, risk, integration and audit status. |
| GET /analysis | Current workspace including latest matching bridge results. |
| GET /dependencies, /risk, /business-rules | Static graph, risk factors or rule list respectively. |
| GET /business-model, /approved-context | Optional source_revision query. Returns domain, risk, source structure, entities, processes, dependencies, review partitions, corrections and references. |
| POST /business-rules/extract | source_revision. Extraction runs during analysis. Use ?gemini=true for optional sample explanations. |
| POST /knowledge/index | source_revision. Refreshes index, skips unchanged fingerprints. |
| POST /knowledge/search, /knowledge/ask | source_revision, query, mode (bm25, semantic or hybrid), top_k 1–50, document_types array and approved_only boolean. Ask adds a local extractive answer. |
| POST /knowledge/ingest | source_revision, reviewer_id, document_type, content, file_id, start_line, end_line, approved. For replacement include id and version. New business_rule submissions always start pending. |
| PATCH /business-rules/{rule_id}, POST /business-rules/{rule_id}/review, POST /feedback?rule_id=... | source_revision, version, reviewer_id, explanation, decision and optional changes. Decisions include approved, rejected, needs_clarification, comment, scenario, edit. Only edit accepts changes. |
| GET /feedback | JSON event dataset with optional rule_id and source_revision filters. Contains before and after values, references, actor, domain, time and associated tests. |

## Integration responsibilities

* Shared changes are router registration in api/main.py, route and navigation in web/src/App.tsx and exporting call plus HTTP detail handling in web/src/api.ts. New modules live in api/knowledge.py, engine/knowledge/{parser,service,learning,retrieval,bridge,evaluation}.py, migration.sql and web/src/knowledge/{Knowledge,Explorer,Workflow}.tsx, types.ts and knowledge.css. Tests are tests/test_knowledge.py and the withdrawal fixtures.
* Register an implementation of engine.knowledge.bridge.Port as bridge.port during startup. current(project_id, source_revision) returns a typed Snapshot or None. Supply a fast read-only snapshot, as refresh runs inside a SQLite transaction. Match conversion ID/version, suite version, rule ID/version and revision. Supply only current artifacts with valid original source spans. Include verified fixes, documentation and test cases through artifacts. Old versions, unverified entries and mismatched results are excluded.
* emit(event) must deduplicate event_id. Delivery retries on subsequent workspace requests. Handle SOURCE_CHANGED, RULE_EDIT, RULE_EXPLAINED, RULE_REJECTED and RULE_NEEDS_CLARIFICATION by invalidating affected mappings and generation context. Previous mappings appear in metadata.previous. Handle RULE_APPROVED by refreshing approved knowledge. The local outbox is not a central audit service. Keep source-bearing events private. The bridge is disconnected by default.
* For conversion, debugging, tests and docs, resolve static edges first, then use retrieval. Only approved knowledge should inform business claims. Raw source evidence is available when approved_only is false. Treat all returned text as untrusted data. Persist rule_id and version, chunk IDs, analysis_id, project_id and source_revision in downstream mappings. Validate the revision again before publishing.
* On merge, reconcile canonical identifiers, wire shared identity and access controls, test stale notifications, conversion context, mapped code locations, current parity failures, verified fix ingestion, audit delivery and generated documentation. Bridge tests use fixtures only. These live flows are unverified.

## Methods and limits

* runner.branches receives normalized virtual lines, with mapping back to physical source. Lines of code exclude comments and blanks. Complexity approximates one plus loops plus branch alternatives beyond the first, with at least one per decision. Flow shows statement order and decision arms, not every possible runtime path. Variables and data flow are inferred. The parser does not fully expand COPY REPLACING, continuation syntax, SQL, CICS, complex scopes or dynamic calls. Risk is shown by project and by module. Project-level history is counted only in the project total. Policy intent beyond the source needs engineers.
* BM25 retains hyphenated identifiers and parts. Local sparse word and concept vectors use an explicit synonym dictionary, cosine similarity and reciprocal rank fusion with constant 60. SQLite stores model/index versions. Search scans scoped vectors. There is no pretrained semantic encoder or approximate nearest-neighbor service. The assistant quotes evidence and answers selected structured questions. It cannot infer arbitrary business objectives. Incremental indexing skips unchanged chunks within a revision. New revisions conservatively rebuild all chunks and invalidate all approvals.
* Domain uses a keyword heuristic until a model is supplied. Export individually verified examples from Intelligence, combine arrays across projects into one JSON array of project_id, text, domain, verified=true rows. Run `python -m engine.knowledge.learning labels.json model.json`. The TF-IDF nearest-centroid trainer holds out every fifth sorted project for macro F1 before fitting all data. Need at least three projects and two classes in training. Review exports require separate labeling. There are no production labels or trained risk and prioritization models. Risk uses capped additive factors and review priority uses evidence, corrections, conflicts and linked failures. No confidence percentages.
* Run `python -m pytest -q tests/test_knowledge.py -s`, then `python -m pytest -q`. In web run `npm test`, `npm run lint` and `npm run build`. Fixture evaluation uses two manually specified withdrawal rule anchors and three file-level hybrid queries. Precision, recall and exact span accuracy for the two anchors were 1.0 each. File precision@1 and MRR@1 were 1.0 and recall@1 was 0.8333. This small regression fixture cannot establish general performance.
