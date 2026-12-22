# LegacyGuard evaluation (2026-12-22 19:55:41)

Modules: CBACT04C, CBTRN02C, CBTRN01C, CBTRN03C, CBACT01C, CBACT02C, CBACT03C, CBCUS01C, CBEXPORT, CBIMPORT, CBSTM03A, COBSWAIT, CSUTLDTC. Runs per source: 1. Models: gemini-3.1-flash-lite (analysis), gemini-3.1-flash-lite (generation, baseline).

## Summary across all modules

| Source | Runs | Failed | Line % | Arm % | Wrong expected % | Bugs caught | Changes noticed | Gemini calls | Tokens in/out | Seconds | Cost USD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sample_data | 13 | 0 | 70.6 | 52.0 | - | - | - | 0 | 0/0 | 2.1 | 0.0 |
| baseline | 13 | 0 | 74.8 | 59.5 | 87.4 | - | - | 13 | 84068/27768 | 21.2 | 0.01952 |
| legacyguard | 13 | 0 | 99.0 | 94.6 | - | 11/13 | 633/892 | 31 | 285208/21554 | 22.0 | 0.03715 |

## Results by module

| Module | Source | Runs | Failed | Line % | Arm % | Wrong expected % | Bugs caught | Changes noticed | Gemini calls | Tokens in/out | Seconds | Cost USD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CBACT04C | sample_data | 1 | 0 | 67.3 | 53.3 | - | - | - | 0 | 0/0 | 1.8 | 0.0 |
| CBACT04C | baseline | 1 | 0 | 74.5 | 60.9 | 88.1 | - | - | 1 | 9626/1816 | 67.5 | 0.00169 |
| CBACT04C | legacyguard | 1 | 0 | 99.7 | 98.9 | - | 1/1 | 30/41 | 3 | 37277/3179 | 15.4 | 0.005 |
| CBTRN02C | sample_data | 1 | 0 | 68.7 | 56.9 | - | - | - | 0 | 0/0 | 1.9 | 0.0 |
| CBTRN02C | baseline | 1 | 0 | 68.1 | 56.9 | 18.2 | - | - | 1 | 10617/2699 | 8.4 | 0.00214 |
| CBTRN02C | legacyguard | 1 | 0 | 100.0 | 99.0 | - | 1/1 | 45/65 | 2 | 27308/1669 | 79.0 | 0.0034 |
| CBTRN01C | sample_data | 1 | 0 | 63.1 | 52.9 | - | - | - | 0 | 0/0 | 1.9 | 0.0 |
| CBTRN01C | baseline | 1 | 0 | 65.7 | 58.6 | 100.0 | - | - | 1 | 6684/1387 | 4.3 | 0.00122 |
| CBTRN01C | legacyguard | 1 | 0 | 100.0 | 98.6 | - | 1/1 | 17/25 | 2 | 17920/1913 | 11.9 | 0.00256 |
| CBTRN03C | sample_data | 1 | 0 | 69.0 | 54.5 | - | - | - | 0 | 0/0 | 1.1 | 0.0 |
| CBTRN03C | baseline | 1 | 0 | 73.6 | 58.0 | 98.4 | - | - | 1 | 9117/1786 | 126.2 | 0.00163 |
| CBTRN03C | legacyguard | 1 | 0 | 99.4 | 96.6 | - | 1/1 | 127/150 | 4 | 44946/2609 | 16.1 | 0.00554 |
| CBACT01C | sample_data | 1 | 0 | 70.2 | 54.5 | - | - | - | 0 | 0/0 | 2.8 | 0.0 |
| CBACT01C | baseline | 1 | 0 | 70.2 | 56.8 | 80.9 | - | - | 1 | 6905/5557 | 11.6 | 0.00291 |
| CBACT01C | legacyguard | 1 | 0 | 100.0 | 97.7 | - | 1/1 | 83/92 | 2 | 18133/1207 | 6.5 | 0.0023 |
| CBACT02C | sample_data | 1 | 0 | 55.7 | 59.1 | - | - | - | 0 | 0/0 | 2.7 | 0.0 |
| CBACT02C | baseline | 1 | 0 | 55.7 | 59.1 | 82.6 | - | - | 1 | 2458/2012 | 4.4 | 0.00105 |
| CBACT02C | legacyguard | 1 | 0 | 100.0 | 95.5 | - | 1/1 | 0/2 | 2 | 5929/580 | 3.4 | 0.00082 |
| CBACT03C | sample_data | 1 | 0 | 56.3 | 59.1 | - | - | - | 0 | 0/0 | 0.7 | 0.0 |
| CBACT03C | baseline | 1 | 0 | 56.3 | 59.1 | 87.9 | - | - | 1 | 2502/2724 | 5.8 | 0.00134 |
| CBACT03C | legacyguard | 1 | 0 | 100.0 | 95.5 | - | 1/1 | 1/3 | 2 | 6073/639 | 4.7 | 0.00086 |
| CBCUS01C | sample_data | 1 | 0 | 56.3 | 59.1 | - | - | - | 0 | 0/0 | 3.7 | 0.0 |
| CBCUS01C | baseline | 1 | 0 | 56.3 | 59.1 | 92.9 | - | - | 1 | 2434/1535 | 3.5 | 0.00086 |
| CBCUS01C | legacyguard | 1 | 0 | 100.0 | 95.5 | - | 1/1 | 1/3 | 2 | 6145/1969 | 5.9 | 0.0014 |
| CBEXPORT | sample_data | 1 | 0 | 85.8 | 50.0 | - | - | - | 0 | 0/0 | 6.0 | 0.0 |
| CBEXPORT | baseline | 1 | 0 | 85.8 | 50.0 | 99.8 | - | - | 1 | 8421/1667 | 20.1 | 0.00151 |
| CBEXPORT | legacyguard | 1 | 0 | 100.0 | 100.0 | - | 1/1 | 112/128 | 2 | 23275/1480 | 13.9 | 0.00292 |
| CBIMPORT | sample_data | 1 | 0 | 78.8 | 52.9 | - | - | - | 0 | 0/0 | 0.8 | 0.0 |
| CBIMPORT | baseline | 1 | 0 | 84.8 | 58.8 | 87.9 | - | - | 1 | 7184/2392 | 5.7 | 0.00168 |
| CBIMPORT | legacyguard | 1 | 0 | 99.5 | 97.1 | - | 1/1 | 64/101 | 3 | 26638/1289 | 12.7 | 0.00318 |
| CBSTM03A | sample_data | 1 | 0 | 89.7 | 61.9 | - | - | - | 0 | 0/0 | 2.5 | 0.0 |
| CBSTM03A | baseline | 1 | 0 | 91.8 | 66.7 | 99.5 | - | - | 1 | 15000/1846 | 12.9 | 0.00224 |
| CBSTM03A | legacyguard | 1 | 0 | 98.6 | 90.5 | - | 0/1 | 105/150 | 3 | 55387/1717 | 18.5 | 0.00623 |
| COBSWAIT | sample_data | 1 | 0 | 100.0 | - | - | - | - | 0 | 0/0 | 0.4 | 0.0 |
| COBSWAIT | baseline | 1 | 0 | 100.0 | - | 100.0 | - | - | 1 | 574/1009 | 2.2 | 0.00046 |
| COBSWAIT | legacyguard | 1 | 0 | 100.0 | - | - | 1/1 | - | 0 | 0/0 | 0.1 | 0.0 |
| CSUTLDTC | sample_data | 1 | 0 | 56.4 | 10.0 | - | - | - | 0 | 0/0 | 0.4 | 0.0 |
| CSUTLDTC | baseline | 1 | 0 | 89.7 | 70.0 | 100.0 | - | - | 1 | 2546/1338 | 3.1 | 0.00079 |
| CSUTLDTC | legacyguard | 1 | 0 | 89.7 | 70.0 | - | 0/1 | 48/132 | 4 | 16177/3303 | 98.0 | 0.00294 |

## Cost and time per module

Totals for each module, all sources and runs, plus its analysis calls.

| Module | Gemini calls | Tokens in/out | Seconds | Cost USD |
| --- | --- | --- | --- | --- |
| CBACT04C | 5 | 59355/8152 | 84.7 | 0.0092 |
| CBTRN02C | 4 | 52008/9123 | 89.3 | 0.00885 |
| CBTRN01C | 4 | 33698/5911 | 18.1 | 0.00573 |
| CBTRN03C | 6 | 66246/8964 | 143.4 | 0.01022 |
| CBACT01C | 4 | 33541/9501 | 20.9 | 0.00716 |
| CBACT02C | 4 | 11650/3797 | 10.5 | 0.00268 |
| CBACT03C | 4 | 11889/4618 | 11.2 | 0.00303 |
| CBCUS01C | 4 | 11812/4754 | 13.1 | 0.00308 |
| CBEXPORT | 4 | 41435/5214 | 40.0 | 0.00623 |
| CBIMPORT | 5 | 42120/5568 | 19.2 | 0.00644 |
| CBSTM03A | 5 | 87157/5838 | 33.9 | 0.01106 |
| COBSWAIT | 2 | 1257/1081 | 2.7 | 0.00056 |
| CSUTLDTC | 6 | 21612/5194 | 101.5 | 0.00424 |

## Unsupported modules

| Module | Status | Reason |
| --- | --- | --- |
| CBPAUP0C | unsupported | Uses IMS DL/I database calls. GnuCOBOL has no IMS runtime, so it cannot run here. |
| CBSTM03B | subroutine | Called by CBSTM03A; it runs, and is tested, through that program. |
| COACCT01 | unsupported | Uses an online CICS transaction (screens and CICS file calls), IBM MQ messaging. GnuCOBOL has no CICS/MQ runtime, so it cannot run here. |
| COACTUPC | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COACTVWC | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COADM01C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COBIL00C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COBTUPDT | unsupported | Uses embedded DB2 SQL. GnuCOBOL has no DB2 runtime, so it cannot run here. |
| COCRDLIC | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COCRDSLC | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COCRDUPC | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| CODATE01 | unsupported | Uses an online CICS transaction (screens and CICS file calls), IBM MQ messaging. GnuCOBOL has no CICS/MQ runtime, so it cannot run here. |
| COMEN01C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COPAUA0C | unsupported | Uses an online CICS transaction (screens and CICS file calls), IMS DL/I database calls, IBM MQ messaging. GnuCOBOL has no CICS/IMS/MQ runtime, so it cannot run here. |
| COPAUS0C | unsupported | Uses an online CICS transaction (screens and CICS file calls), IMS DL/I database calls. GnuCOBOL has no CICS/IMS runtime, so it cannot run here. |
| COPAUS1C | unsupported | Uses an online CICS transaction (screens and CICS file calls), IMS DL/I database calls. GnuCOBOL has no CICS/IMS runtime, so it cannot run here. |
| COPAUS2C | unsupported | Uses an online CICS transaction (screens and CICS file calls), embedded DB2 SQL. GnuCOBOL has no CICS/DB2 runtime, so it cannot run here. |
| CORPT00C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COSGN00C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COTRN00C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COTRN01C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COTRN02C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COTRTLIC | unsupported | Uses an online CICS transaction (screens and CICS file calls), embedded DB2 SQL. GnuCOBOL has no CICS/DB2 runtime, so it cannot run here. |
| COTRTUPC | unsupported | Uses an online CICS transaction (screens and CICS file calls), embedded DB2 SQL. GnuCOBOL has no CICS/DB2 runtime, so it cannot run here. |
| COUSR00C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COUSR01C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COUSR02C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| COUSR03C | unsupported | Uses an online CICS transaction (screens and CICS file calls). GnuCOBOL has no CICS runtime, so it cannot run here. |
| DBUNLDGS | unsupported | Uses IMS DL/I database calls. GnuCOBOL has no IMS runtime, so it cannot run here. |
| PAUDBLOD | unsupported | Uses IMS DL/I database calls. GnuCOBOL has no IMS runtime, so it cannot run here. |
| PAUDBUNL | unsupported | Uses IMS DL/I database calls. GnuCOBOL has no IMS runtime, so it cannot run here. |

## Every run

| Module | Source | Run | OK | Line % | Arm % | Rounds / Stop | Bugs caught | Gemini calls | Tokens in/out | Seconds | Cost USD | Error |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CBACT04C | sample_data | 1 | True | 67.3 | 53.3 | - | - | 0 | 0/0 | 1.8 | 0.0 |  |
| CBACT04C | baseline | 1 | True | 74.5 | 60.9 | - | - | 1 | 9626/1816 | 67.5 | 0.00169 |  |
| CBACT04C | legacyguard | 1 | True | 99.7 | 98.9 | 2 / only_dead_code_left | 1/1 | 3 | 37277/3179 | 15.4 | 0.005 |  |
| CBTRN02C | sample_data | 1 | True | 68.7 | 56.9 | - | - | 0 | 0/0 | 1.9 | 0.0 |  |
| CBTRN02C | baseline | 1 | True | 68.1 | 56.9 | - | - | 1 | 10617/2699 | 8.4 | 0.00214 |  |
| CBTRN02C | legacyguard | 1 | True | 100.0 | 99.0 | 1 / only_dead_code_left | 1/1 | 2 | 27308/1669 | 79.0 | 0.0034 |  |
| CBTRN01C | sample_data | 1 | True | 63.1 | 52.9 | - | - | 0 | 0/0 | 1.9 | 0.0 |  |
| CBTRN01C | baseline | 1 | True | 65.7 | 58.6 | - | - | 1 | 6684/1387 | 4.3 | 0.00122 |  |
| CBTRN01C | legacyguard | 1 | True | 100.0 | 98.6 | 1 / only_dead_code_left | 1/1 | 2 | 17920/1913 | 11.9 | 0.00256 |  |
| CBTRN03C | sample_data | 1 | True | 69.0 | 54.5 | - | - | 0 | 0/0 | 1.1 | 0.0 |  |
| CBTRN03C | baseline | 1 | True | 73.6 | 58.0 | - | - | 1 | 9117/1786 | 126.2 | 0.00163 |  |
| CBTRN03C | legacyguard | 1 | True | 99.4 | 96.6 | 2 / plateau | 1/1 | 4 | 44946/2609 | 16.1 | 0.00554 |  |
| CBACT01C | sample_data | 1 | True | 70.2 | 54.5 | - | - | 0 | 0/0 | 2.8 | 0.0 |  |
| CBACT01C | baseline | 1 | True | 70.2 | 56.8 | - | - | 1 | 6905/5557 | 11.6 | 0.00291 |  |
| CBACT01C | legacyguard | 1 | True | 100.0 | 97.7 | 1 / only_dead_code_left | 1/1 | 2 | 18133/1207 | 6.5 | 0.0023 |  |
| CBACT02C | sample_data | 1 | True | 55.7 | 59.1 | - | - | 0 | 0/0 | 2.7 | 0.0 |  |
| CBACT02C | baseline | 1 | True | 55.7 | 59.1 | - | - | 1 | 2458/2012 | 4.4 | 0.00105 |  |
| CBACT02C | legacyguard | 1 | True | 100.0 | 95.5 | 1 / only_dead_code_left | 1/1 | 2 | 5929/580 | 3.4 | 0.00082 |  |
| CBACT03C | sample_data | 1 | True | 56.3 | 59.1 | - | - | 0 | 0/0 | 0.7 | 0.0 |  |
| CBACT03C | baseline | 1 | True | 56.3 | 59.1 | - | - | 1 | 2502/2724 | 5.8 | 0.00134 |  |
| CBACT03C | legacyguard | 1 | True | 100.0 | 95.5 | 1 / only_dead_code_left | 1/1 | 2 | 6073/639 | 4.7 | 0.00086 |  |
| CBCUS01C | sample_data | 1 | True | 56.3 | 59.1 | - | - | 0 | 0/0 | 3.7 | 0.0 |  |
| CBCUS01C | baseline | 1 | True | 56.3 | 59.1 | - | - | 1 | 2434/1535 | 3.5 | 0.00086 |  |
| CBCUS01C | legacyguard | 1 | True | 100.0 | 95.5 | 1 / only_dead_code_left | 1/1 | 2 | 6145/1969 | 5.9 | 0.0014 |  |
| CBEXPORT | sample_data | 1 | True | 85.8 | 50.0 | - | - | 0 | 0/0 | 6.0 | 0.0 |  |
| CBEXPORT | baseline | 1 | True | 85.8 | 50.0 | - | - | 1 | 8421/1667 | 20.1 | 0.00151 |  |
| CBEXPORT | legacyguard | 1 | True | 100.0 | 100.0 | 1 / all_arms_covered | 1/1 | 2 | 23275/1480 | 13.9 | 0.00292 |  |
| CBIMPORT | sample_data | 1 | True | 78.8 | 52.9 | - | - | 0 | 0/0 | 0.8 | 0.0 |  |
| CBIMPORT | baseline | 1 | True | 84.8 | 58.8 | - | - | 1 | 7184/2392 | 5.7 | 0.00168 |  |
| CBIMPORT | legacyguard | 1 | True | 99.5 | 97.1 | 1 / plateau | 1/1 | 3 | 26638/1289 | 12.7 | 0.00318 |  |
| CBSTM03A | sample_data | 1 | True | 89.7 | 61.9 | - | - | 0 | 0/0 | 2.5 | 0.0 |  |
| CBSTM03A | baseline | 1 | True | 91.8 | 66.7 | - | - | 1 | 15000/1846 | 12.9 | 0.00224 |  |
| CBSTM03A | legacyguard | 1 | True | 98.6 | 90.5 | 1 / plateau | 0/1 | 3 | 55387/1717 | 18.5 | 0.00623 |  |
| COBSWAIT | sample_data | 1 | True | 100.0 | - | - | - | 0 | 0/0 | 0.4 | 0.0 |  |
| COBSWAIT | baseline | 1 | True | 100.0 | - | - | - | 1 | 574/1009 | 2.2 | 0.00046 |  |
| COBSWAIT | legacyguard | 1 | True | 100.0 | - | 1 / all_arms_covered | 1/1 | 0 | 0/0 | 0.1 | 0.0 |  |
| CSUTLDTC | sample_data | 1 | True | 56.4 | 10.0 | - | - | 0 | 0/0 | 0.4 | 0.0 |  |
| CSUTLDTC | baseline | 1 | True | 89.7 | 70.0 | - | - | 1 | 2546/1338 | 3.1 | 0.00079 |  |
| CSUTLDTC | legacyguard | 1 | True | 89.7 | 70.0 | 2 / plateau | 0/1 | 4 | 16177/3303 | 98.0 | 0.00294 |  |

## Assumptions and limits

- Batch programs only (no CICS or DB2)
- ASCII sample data, not EBCDIC binary
- Non-deterministic timestamp/counter fields are masked before comparing
- GnuCOBOL is not the mainframe runtime
- Pass rate on unmodified code is 100% by construction; coverage and caught bugs are the real measures
- Changes noticed: single changes to the checked translation (at most 150 per program) that the tests notice; some changes alter nothing a test could see
- The planted bug is never shown to the model, and is not used to choose tests
- Arm % is '-' for a program without branches; seconds include waits for the free tier's per-minute limit
