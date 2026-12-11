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
- Still to do by hand: open Google AI Studio and fill in the free-tier limits and prices above.
  This was not checked automatically.

Where to look:
- Your project's real limits: https://aistudio.google.com/rate-limit
- Rate-limit rules (per project, not per key; daily quota resets at midnight Pacific): https://aistudio.google.com/docs/rate-limits
- Prices: the Gemini API pricing page in Google AI for Developers

Notes:
- One project and one key for the app. Teammates use their own keys only for their own development.
- Never send confidential code to the free tier. The CardDemo sample is open source (Apache-2.0).
