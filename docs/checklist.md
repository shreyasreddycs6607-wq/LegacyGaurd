# LegacyGuard web app: feature checklist

The web app has to prove one chain end to end on CBACT04C. For every test, Gemini proposed the input, GnuCOBOL produced the expected output, a person approved it, and the suite catches a changed translation. Round 2 runs on Google Meet on **13–14 Dec**, so every P0 item must work by Sat 12 Dec.

**Priority key:** P0 = needed for the Round 2 evaluation. P1 = add if P0 is done by 11 Dec. P2 = build during the 24-hour finale on 28–29 Dec.

## Brief requirements mapped to the app

Every required feature in the Niveus PS 01 brief maps to something visible in the app. The panel should be able to tick each row while you demo.

| Brief asks for | What the app shows | Priority |
| --- | --- | --- |
| A working workflow on one real legacy module, with a cited bottleneck | The home screen names the user (modernization engineer), the bottleneck (no tests) and the module (CBACT04C from AWS CardDemo, Apache-2.0) | P0 |
| Meaningful Gemini use, not just as a coding assistant | Gemini does the analysis, test generation and repair inside the app, and a "Where Gemini is used" panel lists each call type | P0 |
| Executable checks (compiling alone proves nothing) | GnuCOBOL runs every test, and the parity check re-runs the same inputs on Python | P0 |
| Source-line traceability | Every branch, rule and test links to its COBOL lines in the code viewer | P0 |
| A repeatable evaluation script | `eval.py`, plus an Evaluation page listing every run | P0 |
| User review of each change | Review screen with accept, edit and reject per test | P0 |
| Unverified or security-sensitive output flagged for approval | An "Unverified" badge when a test missed the branch Gemini claimed. A "Sensitive" badge on tests using card or account numbers | P0 unverified, P1 sensitive |
| A fair baseline on the same inputs, with correctness, time, tokens and cost per module | LegacyGuard compared with the one-shot Gemini baseline in one table | P0 |
| The demo shows invalid-input handling | Clear messages for a non-COBOL upload, a compile error and a malformed Gemini record | P0 |
| The demo shows API-failure handling | On a 429, a retry counter and backoff, then a clear "quota reached" state that falls back to cached replies | P0 |
| Provenance, credential handling, uncertainty, retries | A provenance line on each test (model, round, run ID). The key stays in the server's `.env`, never in the UI or repo. Unverified claims are flagged. A retry log | P0 |
| Optional: repair loop, diffs, risk flags, attempt history | Repair loop with a round-by-round history and field-level diffs | P0 loop, P1 history |
| Optional: runs in a local container or on Cloud Run | `docker compose up` | P0 local, P2 Cloud Run |
| Deliverable: README with setup, sample license and where Gemini is used | Repo README, linked from the app's About panel | P0 |
| Deliverable: prerecorded demos must be labeled | A "Replay mode" banner on screen whenever cached replies are used | P0 |

## Screen by screen

Six screens plus a small About panel cover the whole workflow, in the order the demo walks through them.

### 1. Home

- [ ] P0: one-click "Load CBACT04C sample" (program, copybooks, CardDemo data)
- [ ] P0: a card naming the user, the bottleneck and the measured outcome
- [ ] P0: the sample's source and license (AWS CardDemo, Apache-2.0)
- [ ] P0: status lights for Gemini key loaded (never shown), GnuCOBOL version, and calls used today
- [ ] P1: upload your own .cbl file with copybooks and data, with clear errors for wrong file types

### 2. Analysis

- [ ] P0: COBOL source in Monaco with line numbers
- [ ] P0: list of paragraphs, where a click jumps to their lines
- [ ] P0: list of branches (IF and EVALUATE) with the condition, line, and then and else lines
- [ ] P0: files the program reads and writes, with copybook and record length
- [ ] P0: any Gemini line number that doesn't match the source gets an "Unverified" flag
- [ ] P1: business rules in plain English, each linked to its lines

### 3. Generate and repair

- [ ] P0: a Start button, with the Gemini model name shown
- [ ] P0: round counter (1 to 4) and a live coverage meter for lines and branches
- [ ] P0: per round, the tests proposed, the branch each targets, and whether it was hit
- [ ] P0: covered lines shaded green and uncovered lines red in Monaco
- [ ] P0: the stop reason (coverage plateau, round limit or quota)
- [ ] P0: error states for a 429 (retry countdown), invalid JSON (logged and sent back to Gemini), and a compile error

### 4. Tests and review

- [ ] P0: a table with test ID, target branch, rationale, a Verified or Unverified badge, and the reviewer's decision
- [ ] P0: test detail showing readable input values, expected output values (timestamps shown as masked), and provenance (model, round, run ID)
- [ ] P0: Accept and Reject per test, plus "accept all verified"
- [ ] P1: edit a value and re-run that test
- [ ] P1: record review time and edit count per test

### 5. Parity check

- [ ] P0: choose a translation (correct, or with the planted rounding bug)
- [ ] P0: run the accepted suite and show a pass and fail summary
- [ ] P0: record- and field-level diff, for example expected 12.50, got 12.51
- [ ] P0: the wording "evidence within the tested inputs", never "guaranteed equivalent"

### 6. Evaluation and report

- [ ] P0: LegacyGuard against the one-shot baseline and the shipped sample data, for coverage, wrong expected outputs, time, tokens and estimated cost
- [ ] P0: a table of every run including failures, from the SQLite log
- [ ] P0: an assumptions and limitations box (batch only, ASCII data, masked timestamps, GnuCOBOL is not the mainframe)
- [ ] P1: export the report as HTML or JSON
- [x] P1: download a runnable test pack (input files, expected outputs, run script) that works without the app

### About panel

- [ ] P0: where Gemini is used, which models, and a link to the README
- [ ] P0: replay mode toggle, with a visible banner when it's on

## Evidence and metrics

Every number on screen comes from a logged run, so the panel can ask "where did that come from?" and you can click through to it. The brief's evaluation criteria name parity, pass rate, coverage, precision and recall, review effort, cost and reliability. Each row below covers one of them.

| Metric | How it's measured | Where it shows | Priority |
| --- | --- | --- | --- |
| Line coverage % | gcov lines hit ÷ executable lines | Generate, Report | P0 |
| Branch coverage % | IF and EVALUATE arms with a hit line ÷ all arms | Generate, Report | P0 |
| Coverage from three sources | The shipped sample data, the one-shot baseline and LegacyGuard, on the same module | Report | P0 |
| Baseline wrong-guess rate | Baseline's guessed outputs compared field by field with GnuCOBOL's real outputs | Report | P0 |
| Parity pass rate | Matching records ÷ all records, per translation | Parity | P0 |
| Planted bugs caught | Planted bugs the suite flags ÷ planted bugs | Parity, Report | P0 (one bug), P1 (several) |
| Gemini calls, tokens, time, cost per module | From the gemini_calls table. Cost = tokens × the price per 1M tokens written in `docs/models.md` | Report | P0 |
| Repair rounds and stop reason | From the loop log | Generate, Report | P0 |
| Reviewer effort | Accept, reject and edit counts, and seconds per decision | Review, Report | P1 |
| Rule extraction precision and recall | Gemini's rules against about 10 rules the team labels by hand for CBACT04C | Analysis, Report | P1 |

The pass rate on unmodified code is 100% by construction, because the expected outputs come from that code. Show it, but say so out loud. The real proof is coverage plus planted bugs caught.

## Guardrails

The brief rules out several things outright, and breaking any of them can cost points even if the app works.

- No chat window as the main feature. Generic code-chat wrappers are out of scope
- No "guaranteed equivalent" anywhere, in the UI, the report or the pitch. Say "evidence within the tested inputs"
- Only open-source or synthetic code and data, with every sample's source and license written down
- The API key never appears in the UI, the repo, screenshots or the demo. Keep it in `.env` and put `.env` in `.gitignore`
- Nothing confidential goes to the free-tier Gemini API, because Google may use those requests to improve its products
- 429s and temporary errors get bounded retries with backoff, then a clear failure state, never an endless spinner
- Check model availability and pricing again on 11 Dec, before the final sprint
- No full-application migration. One module, done properly
- Pre-existing projects are not allowed, so build in the event repo and let the commit history show the work started after registration

## Stand-out features

With 60–70 teams competing, these features show something a "paste COBOL, get Python" demo cannot: proof.

| Feature | Why it stands out | Priority |
| --- | --- | --- |
| Claim vs evidence badge | Gemini says a test hits branch B07, the run shows whether it did, and the badge turns Verified or Unverified. It answers the brief's "flag unverified output" directly | P0 |
| Coverage race chart | Shipped sample data, the one-shot Gemini baseline and LegacyGuard on one chart. The shipped data alone never takes the non-default interest path | P0 |
| Live caught bug | The planted-bug translation fails with 12.50 against 12.51, and the code still compiles | P0 |
| Environment drift check (built 24 Dec, `runner/drift.py`) | The same test compiled with and without `-fsign=EBCDIC` gives −6.25 against +6.25, which shows that even the runtime can change behaviour silently | P1 |
| Mutation score | Small changes are planted in the COBOL (a `>` flipped to `>=`, a value changed) and the suite catches some number of them. A strong, measurable quality number | P2 |
| Runnable test pack | A zip the engineer can run without the app, so the evidence outlives the tool | P1 |
| Pilot plan in the report | How a bank team would trial it on one module in two weeks. The brief lists a pilot plan under user value | P1 |
| Google ADK agent wrapper or Cloud Run deploy | Both are optional in the brief, and both are worth a mention for the Google Cloud sponsor | P2 |

## Sources

Read on 8 Dec 2026:

- [Niveus PS 01 brief: Verified AI Modernization of Legacy Code](https://codered26.xyz/tracks/track-1/problems/ps-1)
- [CODE RED '26 home page](https://codered26.xyz/): rounds and rules
- [CODE RED '26 schedule](https://www.codered26.xyz/schedule): Round 2 on 13–14 Dec via Google Meet, top 60 announced 14 Dec
- [CODE RED '26 FAQ](https://www.codered26.xyz/faq): no pre-existing projects, and the finale continues the same product
