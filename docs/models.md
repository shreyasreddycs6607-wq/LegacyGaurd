# Gemini models and limits

Fill this in from Google AI Studio on 8 Dec, and check it again on 11 Dec
(the brief asks teams to re-check model availability and pricing before the final sprint).

| Use | Model ID | Free-tier limits seen (RPM / requests per day) | Price per 1M input tokens | Price per 1M output tokens | Checked on |
| --- | --- | --- | --- | --- | --- |
| Analysis (few calls, needs quality) | `gemini-3.5-flash` | Not yet checked in AI Studio | Not yet checked | Not yet checked | 11 Dec (live call worked) |
| Test generation and repair (more calls) | `gemini-3.5-flash` | Not yet checked in AI Studio | Not yet checked | Not yet checked | 11 Dec (live job ran 2 rounds) |
| Baseline (one-shot) | same as test generation | | | | |

## What was tried

- `gemini-flash-latest` and `gemini-flash-lite-latest` (the defaults in `engine/config.py`) were tried first.
  One returned 404 and `gemini-flash-lite-latest` returned repeated 503s, so the demo host sets both
  `LG_ANALYSIS_MODEL` and `LG_GENERATION_MODEL` to `gemini-3.5-flash`.
- 21-22 Dec: `gemini-flash-lite-latest` and `gemini-2.5-flash` returned 404 for a new key ("no longer
  available to new users"), and `gemini-3.5-flash` and `gemini-3.5-flash-lite` returned repeated 503s (high
  demand). `gemini-3.1-flash-lite` answered, and the evaluation in `eval/results.md` uses it for every call.
  The defaults in `engine/config.py` are now `gemini-3.5-flash` (analysis) and `gemini-3.1-flash-lite`
  (generation). The demo host still sets its own values.
- Still to do by hand: open Google AI Studio and fill in the free-tier limits and prices above.
  This was not checked automatically.

- 23 Dec: Gemini's own error message gives the free-tier limit of `gemini-3.1-flash-lite` as 15 requests per minute.
  The client now waits as long as that message asks (up to about a minute) instead of giving up after 15 seconds.

## Local models (`LG_BACKEND=ollama`)

Free, and nothing leaves the machine. Measured on 22 Dec on an RTX 4060 with 8 GB:

| Model | Task | Result |
| --- | --- | --- |
| `qwen2.5-coder:7b` | Analysis of CBTRN01C | 83 s, all 18 paragraph purposes. The rules were lost to shortened branch ids; that is fixed, but a full analysis has not been measured since |
| `qwen2.5-coder:7b` | Test generation for CBACT02C | 6 valid tests in 28 s, no new coverage |
| `qwen2.5-coder:7b` | Suggested fixes | 0 of 5 verified, 19-54 s each |
| `qwen3:8b` | Suggested fixes | 1 of 4 verified, 58-147 s each |

So a local model is useful for explaining a private program, and LegacyGuard's own tests need no model at all.
Use Gemini for generation and fixes.

Where to look:
- Your project's real limits: https://aistudio.google.com/rate-limit
- Rate-limit rules (per project, not per key; daily quota resets at midnight Pacific): https://aistudio.google.com/docs/rate-limits
- Prices: the Gemini API pricing page in Google AI for Developers

Notes:
- One project and one key for the app. Teammates use their own keys only for their own development.
- Never send confidential code to the free tier. The CardDemo sample is open source (Apache-2.0).

## OpenAI as a second provider (`LG_BACKEND=openai`)

Only for one feature: generating test inputs (engine/generate.py). Analysis, baseline and suggested
fixes stay on Gemini either way, and GnuCOBOL still decides every expected output - OpenAI only
suggests inputs. Default model is `gpt-5-nano` (`LG_OPENAI_MODEL` to change it); check your own
account's available models first (`GET https://api.openai.com/v1/models`), since not every key can
see every model id. Prices in `engine/config.py` are a placeholder - fill them from OpenAI's pricing
page before relying on the cost figures in eval/.

## How the app calls Gemini

**Suggested fixes, measured live on 22 Dec 2026** (one call per program, one failing test each, planted-bug copies with
comments removed): `gemini-3.5-flash` fixed 10 of 12, and the re-run verified those 10. Its patches for CBIMPORT and
CBSTM03A ran but still differed, and were reported as not verified. An answer took 28 to 208 seconds. With
`gemini-3.1-flash-lite` (about 5 seconds), CBACT04C was fixed and verified on its 14 accepted tests; for CBTRN02C it quoted
code that is not in the file, so the patch was refused. A patch that does not pass now gets one retry, in which the model
sees what still differed. Tried again that way, CBIMPORT was fixed and verified (65 seconds); CBSTM03A still was not, after two attempts.

The defaults in `engine/config.py` are `gemini-3.5-flash` (analysis) and `gemini-3.1-flash-lite`
(generation), both checked live on 22 Dec. The demo server sets its own values through `.env` or the
Render environment settings.

Every call goes through `engine/gemini_client.py`. It keeps a disk cache in `cache/`, supports replay mode
(`LG_REPLAY=1`), retries 429 and 5xx errors four times with exponential backoff and jitter (or for as long as the free tier's per-minute
limit asks), and logs each call
to the `gemini_calls` table in `data/legacyguard.db`. The API key stays in the server's `.env`. It is never
logged, returned by the API or shown in the UI. Only open-source CardDemo code is sent to the free tier.
