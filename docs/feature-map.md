# Where every feature is

The front end was redesigned on 29 Dec 2026. Nothing was removed. The API kept every route and field; it only got new ones.

## Baseline

| Check | Before | After |
| --- | --- | --- |
| Python tests | 1,036 passed | 1,059 passed |
| Web tests | 76 passed | 98 passed |
| Type check, lint, production build | pass (lint: warnings only) | pass (lint: warnings only) |
| Script for the first screen, compressed | 820 KB | 101 KB; the code editor and each screen load when opened |

## Sections

| Section | Address | Also in it |
| --- | --- | --- |
| Dashboard | `/` | start, upload, samples, recent projects, what waits, what failed, guided tour |
| Projects | `/projects` | `/programs` (all 44 CardDemo programs), `/portfolio` (all programs compared) |
| Modernize | `/modernize/<project>` | `/reviews` (review queue), `/translate` (Convert code), the Test lab |
| Knowledge | `/knowledge` | rule library, documents, glossary, full workspace |
| Reports | `/reports` | `/report` (program report), `/portfolio` |
| Settings | `/settings` | AI and ML, security, storage, workspace, status |
| Activity | `/activity` | who did what and when, filters, Excel download |

The app opens with a sign-in page (`web/src/SignIn.tsx`). The signed-in ID is written beside every decision.

## Existing features and their new places

| Feature | Before | Now |
| --- | --- | --- |
| Program list, search, program card, facts panel, news, CobolBot | Home `/` | Projects, Programs `/programs` |
| Upload, recognising a program or a zip | Home | Programs; Dashboard for a new project |
| Analysis | `/analysis` | Modernize, Test lab, same address |
| Generate tests, repair loop, write a test by hand | `/generate` | Test lab, same address |
| Accept and reject tests | `/review` | Test lab, same address |
| Parity check in eight languages, planted bugs, edit a line, new inputs, mutation score | `/parity` | Test lab, "Behavior verification", same address |
| Line by line | `/trace` | Test lab, same address |
| Program report as page, PDF, HTML, test pack; evaluation | `/report` | Reports, Program report, same address |
| Portfolio, call map, PDF | `/portfolio` | Projects and Reports, "All programs", same address |
| Convert code in any language | `/translate` | Modernize, Convert code, same address; also from the Convert stage with the program filled in |
| Project list, examples, own files | `/modernize` | Projects and Modernize |
| Pipeline with 24 steps, cancel, run from a step, log | tab Pipeline | Overview of the project, grouped in five stages |
| Source, versions, change the source | tab `source` | Understand, Source and copybooks |
| Rules, review, correction, writing a rule | tab `rules` | Business rules, Rules |
| Code, versions, differences, change by hand, bundled versions | tab `code` | Convert |
| Test cases, own tests, AI tests | tab `tests` | Test and verify, Test cases |
| Comparison, policy for differences | tab `comparison` | Test and verify, Side by side |
| Diagnosis, correction, new inputs | tab `failures` | Test and verify, Failures and fixes; Test strength; Repair history |
| Final decision | tab `approval` | Review and finish, Decision |
| Documents, download | tab `documents` | Review and finish, Report and export; Reports |
| Traceability, history | tabs `traceability`, `history` | Review and finish; Reports, Technical view |
| Knowledge workspace with eight tabs | `/knowledge` | `/knowledge/workspace`; each tab has an address: `dependencies`, `business-model`, `review`, `knowledge-base`, `search`, `assistant`, `policies` |
| Sample companies | Knowledge, Modernize | the same, and the Dashboard tour |
| About: models, key loaded, calls today, replay mode, licence | dialog in the side bar | Settings |

## New

- One **Start Modernization** button on the existing pipeline. It stops for a missing part, a rule to decide, failed tests and the final approval, and says why.
- **Review queue** over all projects, with evidence, effect, suggested step and the decision itself.
- **Coverage**, **Test strength**, **Repair history** and **Runtime details** of a project, from results that were already stored.
- **Ask** in plain words. It quotes stored evidence; no AI model writes the answer.
- **Executive** and **Technical** view of a project's report.
- **Simple** and **Advanced**: Simple puts some parts behind "More". Failures, warnings and server problems show in both.

## Names

| Name in the code and older documents | Name on the screen |
| --- | --- |
| Parity | Behavior verification |
| RAG, BM25, concept vectors | Ask, "How it searches" |
| Mutation testing | Test strength |
| Execution diagnostics | Runtime details |
| Repair loop, correction | Suggested fixes, Failures and fixes |
| Domain classification | Detected business domain |
| Local Outlier Factor | Unusual behavior detected |
| Additive risk score | Migration risk assessment |

## Known limits

- There are accounts but no roles: everybody who signs in sees everything and can decide. The four demo accounts share a password that is public with the source code.
- The activity log lists actions, not opened screens. It is in the database, so on the free Render plan a deploy erases it.
- The stages convert to Python only. Other languages go through Convert code, and their result is not part of the project.
- Mutation testing works on CardDemo programs in the Test lab, not on a project's own tests.
- A project cannot be made from a source whose copybook is missing, because GnuCOBOL refuses it. The message names the copybook.
- Coverage of a project counts outcomes from the lines that ran. An outcome without a statement of its own is not measurable.
- The review queue shows five projects at a time and reads each one when it is shown.
