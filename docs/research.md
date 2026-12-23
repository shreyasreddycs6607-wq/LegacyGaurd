# What the research says, and what LegacyGuard does with it

Written 23 Dec 2026. We read the abstract and introduction of each paper below, and the method and results sections of the
ones we built on, not every page. One paper from the reading list, COBRAIN (EASE 2025, ACM), was behind a login and was
not read; nothing here relies on it.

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

## What we measured

Method: LegacyGuard's own tests, with Gemini switched off, on the 18 programs that have such conditions or other written
limits. Bugs were planted in the COBOL. "Before" is the same code with the two limit steps turned off.

| Planted bugs caught | Before | After |
| --- | --- | --- |
| Every `<`, `<=`, `>`, `>=` moved by one (57) | 25 | 32 |
| A mixed sample of all other changes (520) | 420 | 421 |

- The seven new ones are all limits on amounts and dates: the credit limit and expiry date in `CBTRN02C`, both ends of
  the date range in `CBTRN03C`, the balance in `COBIL00C`, and two credit checks in `COPAUA0C`.
- The 25 still missed are mostly loop counters, database error codes and message lengths. At least one is a
  real limit, the age at which an authorisation expires in `CBPAUP0C` (line 284), and the search does not find it yet.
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
