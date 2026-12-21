# LegacyGuard evaluation (2026-12-21 15:23:34)

Modules: CBACT04C. Runs per source: 1. Models: gemini-3.1-flash-lite (analysis), gemini-3.1-flash-lite (generation, baseline).

## Summary across all modules

| Source | Runs | Failed | Line % | Arm % | Wrong expected % | Bugs caught | Gemini calls | Tokens in/out | Seconds | Cost USD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sample_data | 1 | 0 | 67.3 | 52.2 | - | - | 0 | 0/0 | 0.3 | 0.0 |
| baseline | 1 | 0 | 74.5 | 59.8 | 100.0 | - | 1 | 9626/2706 | 2.3 | 0.00204 |
| legacyguard | 1 | 0 | 71.1 | 58.7 | - | 0/1 | 4 | 51492/3298 | 39.8 | 0.00647 |

## Results by module

| Module | Source | Runs | Failed | Line % | Arm % | Wrong expected % | Bugs caught | Gemini calls | Tokens in/out | Seconds | Cost USD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CBACT04C | sample_data | 1 | 0 | 67.3 | 52.2 | - | - | 0 | 0/0 | 0.3 | 0.0 |
| CBACT04C | baseline | 1 | 0 | 74.5 | 59.8 | 100.0 | - | 1 | 9626/2706 | 2.3 | 0.00204 |
| CBACT04C | legacyguard | 1 | 0 | 71.1 | 58.7 | - | 0/1 | 4 | 51492/3298 | 39.8 | 0.00647 |

## Cost and time per module

Totals for each module, all sources and runs, plus its analysis calls.

| Module | Gemini calls | Tokens in/out | Seconds | Cost USD |
| --- | --- | --- | --- | --- |
| CBACT04C | 6 | 73565/9497 | 42.4 | 0.01115 |

## Every run

| Module | Source | Run | OK | Line % | Arm % | Rounds / Stop | Bugs caught | Gemini calls | Tokens in/out | Seconds | Cost USD | Error |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CBACT04C | sample_data | 1 | True | 67.3 | 52.2 | - | - | 0 | 0/0 | 0.3 | 0.0 |  |
| CBACT04C | baseline | 1 | True | 74.5 | 59.8 | - | - | 1 | 9626/2706 | 2.3 | 0.00204 |  |
| CBACT04C | legacyguard | 1 | True | 71.1 | 58.7 | 4 / round_limit | 0/1 | 4 | 51492/3298 | 39.8 | 0.00647 |  |

## Assumptions and limits

- Batch programs only (no CICS or DB2)
- ASCII sample data, not EBCDIC binary
- Non-deterministic timestamp/counter fields are masked before comparing
- GnuCOBOL is not the mainframe runtime
- Pass rate on unmodified code is 100% by construction; coverage and caught bugs are the real measures
