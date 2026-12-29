# Where every feature is

The app opens with a sign-in page (`web/src/SignIn.tsx`). The signed-in ID is written beside every decision.

| Menu | Address | What it holds |
| --- | --- | --- |
| Load module | `/` | upload, all 44 CardDemo programs, program card, facts and news, CobolBot |
| Analysis | `/analysis` | what each paragraph, branch and file does |
| Generate tests | `/generate` | test inputs, the repair loop, a test written by hand |
| Review | `/review` | accept, reject or change each test |
| Parity check | `/parity` | a translation in eight languages against the original, planted bugs, new inputs, test strength |
| Report | `/report` | one program as a page, PDF or HTML, and the test pack |
| Line by line | `/trace` | coverage in the source |
| Knowledge | `/knowledge` | rules, dependencies, business model, engineer review, documents, search, assistant, policies, sample companies |
| All programs | `/portfolio` | every program compared, the call map |
| Modernize | `/modernize` | projects; pipeline, source, rules, code, tests, comparison, failures, traceability, approval, documents, history |
| Convert code | `/translate` | conversion between ten languages |
| Activity | `/activity` | who did what and when, filters, Excel download |

Signing out, and "About and settings" (models, key loaded or not, calls today), are at the bottom of the menu.

Knowledge, Business model, shows a program as numbered steps in plain words. The words come from fixed patterns
(`web/src/knowledge/plain.ts`), not from AI; a statement that no pattern covers is shown as its COBOL. A click opens the code there.

A redesign with seven sections was tried on 29 Dec 2026 and taken back the same day. It is in the git history at `d617322`.

## Known limits

- There are accounts but no roles: everybody who signs in sees everything and can decide. The four demo accounts share a password that is public with the source code.
- The activity log lists actions, not opened screens. It is in the database, so on the free Render plan a deploy erases it.
- Modernize converts to Python only. Other languages go through Convert code, and their result is not part of the project.
- A project cannot be made from a source whose copybook is missing, because GnuCOBOL refuses it. The message names the copybook.
