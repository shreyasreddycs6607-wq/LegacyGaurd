# LegacyGuard evaluation (2026-12-21 17:51:40)

Modules: CBACT04C. Runs per source: 1. Models: gemini-3.1-flash-lite (analysis), gemini-3.1-flash-lite (generation, baseline).

## Summary across all modules

| Source | Runs | Failed | Line % | Arm % | Wrong expected % | Bugs caught | Gemini calls | Tokens in/out | Seconds | Cost USD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sample_data | 1 | 0 | 67.3 | 53.3 | - | - | 0 | 0/0 | 0.3 | 0.0 |
| baseline | 1 | 0 | 74.5 | 60.9 | 100.0 | - | 1 | 9626/2706 | 2.2 | 0.00204 |
| legacyguard | 1 | 0 | 78.9 | 71.7 | - | 1/1 | 4 | 51508/3034 | 26.4 | 0.00636 |

## Results by module

| Module | Source | Runs | Failed | Line % | Arm % | Wrong expected % | Bugs caught | Gemini calls | Tokens in/out | Seconds | Cost USD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CBACT04C | sample_data | 1 | 0 | 67.3 | 53.3 | - | - | 0 | 0/0 | 0.3 | 0.0 |
| CBACT04C | baseline | 1 | 0 | 74.5 | 60.9 | 100.0 | - | 1 | 9626/2706 | 2.2 | 0.00204 |
| CBACT04C | legacyguard | 1 | 0 | 78.9 | 71.7 | - | 1/1 | 4 | 51508/3034 | 26.4 | 0.00636 |

## Cost and time per module

Totals for each module, all sources and runs, plus its analysis calls.

| Module | Gemini calls | Tokens in/out | Seconds | Cost USD |
| --- | --- | --- | --- | --- |
| CBACT04C | 6 | 73581/9233 | 28.9 | 0.01104 |

## Every run

| Module | Source | Run | OK | Line % | Arm % | Rounds / Stop | Bugs caught | Gemini calls | Tokens in/out | Seconds | Cost USD | Error |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CBACT04C | sample_data | 1 | True | 67.3 | 53.3 | - | - | 0 | 0/0 | 0.3 | 0.0 |  |
| CBACT04C | baseline | 1 | True | 74.5 | 60.9 | - | - | 1 | 9626/2706 | 2.2 | 0.00204 |  |
| CBACT04C | legacyguard | 1 | True | 78.9 | 71.7 | 4 / round_limit | 1/1 | 4 | 51508/3034 | 26.4 | 0.00636 |  |

## Assumptions and limits

- Batch programs only (no CICS or DB2)
- ASCII sample data, not EBCDIC binary
- Non-deterministic timestamp/counter fields are masked before comparing
- GnuCOBOL is not the mainframe runtime
- Pass rate on unmodified code is 100% by construction; coverage and caught bugs are the real measures
