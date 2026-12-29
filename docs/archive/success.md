# Success criteria: what the app shows, the metric and the gap

| Criterion | What the app shows | Metric | Gap |
| --- | --- | --- | --- |
| Working, verified workflow on a real module | The full chain on CBACT04C: analysis, generated tests run on GnuCOBOL, review, parity | Tests run, verified tests, parity pass rate | Live coverage is low (30.5% lines, 25.0% arms on 11 Dec) because generated tests miss XREFFILE records. Only CBACT04C is ready |
| Measured evidence, not claims | Coverage meters, Verified and Unverified badges, field-level diffs, every run in the report | Line %, arm %, planted bugs caught, wrong-guess rate of the baseline | `eval/results.md` has not been generated on the demo host yet |
| Fair baseline on the same inputs | Report: sample data, one-shot Gemini baseline and the LegacyGuard loop side by side | Coverage, wrong expected outputs, calls, tokens, seconds, cost per module | Numbers depend on an `eval.py` run; none recorded yet |
| Value to a practitioner | Review effort per test (edits, seconds), a pilot plan in [pilot.md](../pilot.md) | Seconds and edits per accepted test | No practitioner feedback collected yet. Template in [feedback.md](feedback.md) |
