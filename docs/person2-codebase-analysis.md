# Modernization and validation: what was there, what was added

Branch `feature/modernization-validation`, 29 December 2026. Person 2's track. Person 1's track is `feature/knowledge-intelligence`. Both are joined on `integration/legacyguard-day2`.

## Architecture before the change

| Part | What it does |
| --- | --- |
| `api/main.py` | FastAPI app, all routes, background jobs in threads, serves `web/dist` |
| `engine/` | Gemini client (retry, cache, replay), analysis, test generation, conversion to 12 languages, chatbot, SQLite (`db.py`) |
| `runner/` | GnuCOBOL build and run, copybook layouts, parser for paragraphs and conditions, coverage, parity, line trace |
| `web/` | React, Vite, TypeScript, Tailwind |

Checks before the change: 699 Python tests passed, 59 web tests passed, type check and build passed. No failure existed before.

## What each requirement had already

| Requirement | Before | Now |
| --- | --- | --- |
| Direct conversion (Convert code) | Complete, 12 languages | Unchanged |
| Conversion that follows approved rules | None | `engine/pipeline/convert.py`, Python only |
| Versions of converted code | None | Kept, compared, accepted or refused by an engineer |
| Test inputs | Complete for CardDemo modules | Also from the conditions and PICs of any console program (`testgen.py`) |
| Running COBOL and Python in isolation | Complete (`runner/anylang.py`) | Reused. Refuses to run when programs cannot be shut in |
| Parity | Field by field for modules, text for uploads | Six policies, counts beside percentages, side by side |
| Failure diagnosis | A model's explanation of one difference | Simple checks first, a model on request, always marked as suspected |
| Pipeline over all steps | None | 24 stages, kept in SQLite (`flow.py`) |
| Traceability | Line by line for the 13 programs with a translation | From rule to code, tests, result and decision, with CSV and Markdown |
| Documents | PDF and HTML report | Also seven Markdown documents and a package |
| Audit trail, final decision | None | Append-only events; a decision tied to exact versions |
| Unusual runs | None | Local Outlier Factor, once there are 40 runs of a runtime |

## How a project flows

source revision -> parser -> rules and review -> approved context -> code version -> test suite -> both programs run -> comparison -> diagnosis -> corrected version (a proposal) -> comparison -> new inputs -> decision -> documents.

Every result stores the versions it was made from. "Out of date" is worked out by comparing those with the versions that count now, so nothing has to be marked or deleted when a source, a rule or the code changes.

## Choices

- **No new package.** Contracts use pydantic, which FastAPI brings. The outlier factor is 20 lines of Python.
- **Database.** Four new tables (`pl_projects`, `pl_artifacts`, `pl_runs`, `pl_events`), made with `CREATE TABLE IF NOT EXISTS` when the server starts. No existing table changes. Triggers refuse to change or delete an event.
- **Person 1's work is not rebuilt.** `engine/pipeline/knowledge.py` holds the interface and `engine/pipeline/link.py` joins it to their workspace. There is one record of each rule, theirs: a review on the Rules tab is written there, and a review on the Knowledge screen counts in the pipeline. The pipeline hands back code mappings, test results and accepted fixes. Without the service its stages are `skipped` with the reason, and the withdrawal example brings three labelled demonstration rules.
- **Rule to test links are measured.** GnuCOBOL's statement trace says which lines a test ran. A test belongs to a rule when it ran one of the rule's lines.
- **Python only** in the pipeline. The other languages stay in Convert code.

## Showing it to a panel, without a model

1. Modernize, "Use the withdrawal example", type your name at the top, "Start the pipeline". It stops: an engineer is needed.
2. Rules: approve the five rules that the parser found. `BR-005` is the one that matters: a withdrawal needs enough balance.
3. Code: "Use the version with a planted mistake". Say that it is a testing fixture.
4. Pipeline: "Go on". Two tests differ, both where the balance equals the amount. "Look at the failures" shows `>=` in the COBOL beside `>` in the Python, and rule BR-005.
5. Code: "Use the reference". It is a proposal. "Test version 2", then "Accept".
6. Pipeline: "Go on". New inputs run and it stops for the decision.
7. Approval: read the open points, approve. Pipeline: "Go on" to the end.
8. Traceability and Documents. Then edit rule BR-005: the approval no longer counts.

With a model, leave out step 3: Gemini writes the code in step 4, and "Ask Gemini for a corrected version" replaces step 5. On 29 December its first version matched 21 of 24 tests and its second correction 24 of 24. Such numbers change from run to run. CBACT04C did not match after three corrections with the light model.

## Joining the two branches

Done on 29 December. The overlaps were `api/main.py` (imports) and `web/src/App.tsx` (menu and routes). `tests/test_link.py` checks both directions.

A bundled CardDemo program has one knowledge project, named after the module, shared by the Knowledge screen and every pipeline project on that program. Any other program has its own, named after the pipeline project (`P-...`). Changing the source starts a new review.

## Limits

- LegacyGuard has no sign-in. The name on a decision is as typed, and the history says so.
- Programs with CICS, DB2, IMS or MQ are refused by the pipeline. CardDemo's own ones can still be tested on the other screens.
- One pipeline runs at a time on a server.
- The parser does not follow `REDEFINES`, reference modification or computed file names when it proposes inputs. Then the model proposes inputs, or an engineer writes them.
- Results are evidence within the tested inputs, on GnuCOBOL and not on a mainframe.
