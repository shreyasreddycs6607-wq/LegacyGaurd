# Demo script (about 8 minutes)

Every step is **live** unless it says **replay**. Before the call, open the live site once so Render wakes
up (the free plan sleeps after idle time), and check `/api/health` shows GnuCOBOL and the key loaded.

| Time | Screen | What to do | What to say | Live or replay |
| --- | --- | --- | --- | --- |
| 0:00 | Home | Point at the three steps and the scope line | The user is a modernization engineer. The bottleneck is legacy code with no tests. Gemini suggests inputs; the original program decides the expected outputs | Live |
| 0:40 | Home | Upload `notes.txt` | Invalid input: the app refuses a non-COBOL file with a clear message | Live |
| 1:00 | Home | Upload a `.cbl` with a syntax error | Compile error: cobc's message and the line number are shown | Live |
| 1:20 | Home | Load CBACT04C | Real CardDemo program, Apache-2.0, compiled on GnuCOBOL 3.1.2 | Live |
| 1:40 | Analysis | Click a paragraph, then a branch arm. Point at the Risk column | The parser finds paragraphs and branches. Gemini writes the rules. Wrong line claims are flagged Unverified | Live (Gemini) |
| 2:40 | Generate | Start the loop. Show the round counter, coverage meters and the rounds table | Each proposed test runs on GnuCOBOL. Uncovered arms go back to Gemini, up to 4 rounds | Live (Gemini) |
| 4:00 | Review | Open a test. Accept one, reject one, edit a value and re-run | The engineer decides. Provenance shows the model, round and run ID | Live |
| 5:00 | Parity | Run the correct translation, then the buggy one | The bug compiles and runs, but the suite catches it: expected 12.50, found 12.51. This is evidence within the tested inputs | Live |
| 6:00 | Generate | Restart the API with `LG_SIMULATE_429=1`, start a run | API failure: the retry counter and backoff, then "Gemini quota reached - using saved replies" | **Replay** (saved replies) |
| 7:00 | About | Show replay mode and the amber Replay mode badge in the status bar | Recorded parts are labelled on screen whenever saved replies are used | **Replay** |
| 7:30 | Report | Show the three sources, cost and time, every run including failures | `python eval.py` writes the same tables to eval/results.md | Live |

## Fallbacks

- Gemini quota runs out during the call: turn on replay mode in About and say so.
- Render is slow to wake: run locally with `docker compose up`.

## Before the demo

- Fix the known gap in [brief-map.md](brief-map.md): generated tests need matching XREFFILE records, or most
  of them abend and coverage stays low.
- Run `python eval.py` once so the Report screen has numbers.
