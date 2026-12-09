# Gemini models and limits

Fill this in from Google AI Studio on 8 Dec, and check it again on 11 Dec
(the brief asks teams to re-check model availability and pricing before the final sprint).

| Use | Model ID | Free-tier limits seen (RPM / requests per day) | Price per 1M input tokens | Price per 1M output tokens | Checked on |
| --- | --- | --- | --- | --- | --- |
| Analysis (few calls, needs quality) | | | | | |
| Test generation and repair (more calls) | | | | | |
| Baseline (one-shot) | same as test generation | | | | |

Where to look:
- Your project's real limits: https://aistudio.google.com/rate-limit
- Rate-limit rules (per project, not per key; daily quota resets at midnight Pacific): https://aistudio.google.com/docs/rate-limits
- Prices: the Gemini API pricing page in Google AI for Developers

Notes:
- One project and one key for the app. Teammates use their own keys only for their own development.
- Never send confidential code to the free tier. The CardDemo sample is open source (Apache-2.0).
