# What the research says, and what LegacyGuard does with it

Written 23 Dec 2026, extended 24 Dec 2026 after reading the 22 papers we could open in full. One more paper from the
reading list, COBRAIN (EASE 2025, ACM), is behind a login and was not read; nothing here relies on it.

## Added because of these papers

| What LegacyGuard does | Paper | What it found |
| --- | --- | --- |
| Tests on the exact values where a condition changes its answer (`engine/limit_search.py`, `limit_tests`) | [SEDCoT](https://arxiv.org/abs/2607.04092) | Tests at corner cases found bugs that model-written tests with similar coverage missed |
| | [Ironproof](https://arxiv.org/abs/2610.11073) | A `<` written for `<=` shows only when a value is exactly on the limit |
| | [Boundary values with LLMs](https://arxiv.org/abs/2501.14465) | Studies boundary values as test inputs, by the faults they find and the code they cover |
| Bugs planted in the COBOL itself, to measure any program's tests (`runner/cobol_mutate.py`) | [Just et al., FSE 2014](https://doi.org/10.1145/2635868.2635929) | Noticing planted changes goes with finding real faults, beyond what coverage explains |
| | [ACH at Meta](https://arxiv.org/abs/2501.12862) | 49% of the tests that alone caught a planted bug added no line coverage |
| | [Equivalent mutants](https://arxiv.org/abs/2408.01760) | Some planted changes alter nothing, so a score is never read as "missing out of 100%" |
| The smallest input that still fails, shown to the engineer and given to the second try at a fix (`runner/shrink.py`) | [SEDCoT](https://arxiv.org/abs/2607.04092) | Shrinking helped, when used in the last round only: too early, it can hide other causes |
| | [PGS](https://arxiv.org/abs/2506.18315) | Small, targeted feedback fixed more bugs than a full failing test |
| Finds where the COBOL drops the leading digits of a result, and tests it (`runner/lost_digits.py`, `engine/overflow_search.py`) | [Ironproof](https://arxiv.org/abs/2610.11073) | Cutting a result to its field was the main reason its proofs and GnuCOBOL disagreed |
| Checks a translation, and a suggested fix, on inputs no accepted test uses (`engine/fresh.py`) | [Program repair survey](https://arxiv.org/abs/2405.01466) | A fix that fits only the tests is a main open problem of automated repair |
| Shows the nearest input on which both programs agree (`runner/shrink.py`) | [Program repair survey](https://arxiv.org/abs/2405.01466) | A failing input beside a nearly identical passing one helps find the cause |
| Groups differences by field and by how they go wrong (Parity) | [SEDCoT](https://arxiv.org/abs/2607.04092), [Translating to Rust](https://arxiv.org/abs/2405.11514) | Both group failures, so that each cause is looked at once |
| Shows which planted bugs only this test notices (Review) | [ACH at Meta](https://arxiv.org/abs/2501.12862) | Engineers wanted to see what a test adds before accepting it |
| A test pack that runs in CI without the app | [Bankdata's pipeline](https://arxiv.org/abs/2604.00936) | A bank runs its COBOL tests with GnuCOBOL in a container, inside its pipeline |
| Runs the accepted tests under other compiler settings (`runner/drift.py`) | [Bankdata's pipeline](https://arxiv.org/abs/2604.00936), [Ironproof](https://arxiv.org/abs/2610.11073) | Both rest on GnuCOBOL standing in for the mainframe, so its settings matter |
| Two records for each record type, calendar edge dates, one record more than a table holds (`engine/layout_inputs.py`) | [Lost in Translation](https://arxiv.org/abs/2308.03109) | A third of translation bugs were about data: parsing, types and layout |

## What we measured

### 24 Dec: more checks

All without Gemini.

- **Whole jobs on the 13 translated programs**, with and without the last row of the table above. Changes to the
  translation that the tests notice went from 566 to 651 of 892, nearly all in `CBIMPORT` (25 to 74 of 101) and
  `CSUTLDTC` (17 to 51 of 132). The planted bugs caught went from 11 to 13 of 13. **That second number is not
  independent:** we added the date and table tests after seeing which two bugs were missed. Ten of the 13 programs did not change.
- **Lost digits.** 46 statements in 15 of the 43 programs that run can lose leading digits. Looking for them found a real
  mistake in our own `CBTRN03C` translation, now fixed.
- **New inputs.** The 13 correct translations matched GnuCOBOL on 780 of 780 new inputs. The same kind of input showed 10
  of the 13 planted bugs, so it adds to the limit tests and does not replace them.
- **Compiler settings.** Reading signs the PC way changes 26 of 27 `CBTRN02C` tests and 8 of 21 `CBACT04C` tests. A
  recompile alone can change results.
- **The 30 online programs.** Branches no test reached went from 343 to 309 of 2307 (average coverage 87.5% to 88.0%),
  because every field a user can type in now gets odd values. Many of the rest cannot be reached by any input. On the way we
  fixed our stand-in: its clock stood still, so a second MQ request in one run always failed on a duplicate key.
  With that fixed, a test shows that `COPAUA0C`, whose limit is written as 500 requests, answers 501.

**Tried and dropped on 24 Dec.**
- Ranking suspicious COBOL lines by which tests fail on them pointed to the right place for 2 of 13 planted bugs.
- Hunting the planted COBOL bugs that no test noticed with 40 random inputs caught 5 of 151 more, over nine programs, for up to 54 seconds each.

### 23 Dec: tests on the limits

Method: LegacyGuard's own tests, with Gemini switched off, on the 18 programs that have such conditions or other written
limits. Bugs were planted in the COBOL. "Before" is the same code with the two limit steps turned off.

| Planted bugs caught | Before | After |
| --- | --- | --- |
| Every `<`, `<=`, `>`, `>=` moved by one (57) | 25 | 32 |
| A mixed sample of all other changes (520) | 420 | 421 |

- The seven new ones are all limits on amounts and dates: the credit limit and expiry date in `CBTRN02C`, both ends of
  the date range in `CBTRN03C`, the balance in `COBIL00C`, and two credit checks in `COPAUA0C`.
- The 25 still missed are mostly loop counters, database error codes and message lengths. At least one is a
  real limit, the age at which an authorisation expires in `CBPAUP0C` (line 284). The search has found that one since 24 Dec.
- The search added up to about 30 seconds to a generation job, with nine jobs running at once.

**Tried and dropped.** Following ACH, we aimed test generation at the planted COBOL bugs that no test noticed. On 15
programs that run on the stand-in, its tests caught 441 of 629 bugs it had not aimed at, against 440 without it, for 6 to
53 more seconds a job. Most of
what is left changes nothing a test can see, such as clearing a field that is already clear. The step is not in the
product. We did not try it with Gemini writing the inputs.

## What supports the design we already had

- **The original program decides the expected output.** [The oracle survey](https://doi.org/10.1109/TSE.2014.2372785) names
  this the bottleneck of testing. SEDCoT also uses GnuCOBOL as the reference.
- **Translations need checking.** [Lost in Translation](https://arxiv.org/abs/2308.03109): models translated correctly
  between 2.1% and 47.3% of the time. [COBOL-Coder](https://arxiv.org/abs/2604.03986): even a model trained for COBOL is
  often wrong. [Code hallucinations](https://arxiv.org/abs/2404.00971) lists the ways.
- **A fixed pipeline, not a free-running agent.** [Orchestration for COBOL to Python](https://arxiv.org/abs/2605.09894):
  the same accuracy for up to 3.5 times fewer tokens.
- **Uncovered branches go back to the model.** [CoverUp](https://arxiv.org/abs/2403.16218).
- **Failures go back to the model.** [Self-Debugging](https://arxiv.org/abs/2304.05128) and the
  [program repair survey](https://arxiv.org/abs/2405.01466).
- **Stand-ins for CICS, DB2 and IMS.** [IBM's COBOL to Java testing](https://arxiv.org/abs/2504.10548) does the same.
- **Plain checks first, a model's opinion second.** [IBM's quality evaluation](https://arxiv.org/abs/2507.23356) combines both.
- **Explaining old code with a model is useful but hard to score.** [Legacy documentation](https://arxiv.org/abs/2411.14971),
  which is why every line Gemini cites is checked against the parser.
- **A small local model is a fair fallback.** [Small models](https://arxiv.org/abs/2507.03160).
- **COBOL tools in a container.** [Bankdata's pipeline](https://arxiv.org/abs/2604.00936).
- **Tests for legacy code with formal tools.** [UnitTenX](https://arxiv.org/abs/2510.05441), a different route to the same goal.

## What speaks against us

- [Translating to Rust](https://arxiv.org/abs/2405.11514) found that asking for a new translation often worked better than
  repairing one with failing inputs. LegacyGuard only repairs, and shows a fix as verified only after re-running the tests.
- Ironproof aims for proof. LegacyGuard does not: its results are evidence within the tested inputs. Proof has limits too:
  its solver could model none of the CardDemo programs from end to end.
