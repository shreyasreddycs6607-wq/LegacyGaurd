"""Optional cloud backend, used only to suggest test INPUTS (engine/generate.py); GnuCOBOL still decides
every expected output. Chosen with LG_BACKEND=openai; engine/gemini_client.py calls it, and only for that
one feature - analysis, baseline and suggested fixes stay on Gemini. Shaped like engine/ollama_client.py."""
import json
import os
import urllib.error
import urllib.request

API_URL = "https://api.openai.com/v1/chat/completions"
MAX_OUTPUT = 8192


class OpenAIModelError(Exception):
    pass


def key_loaded() -> bool:
    return bool(os.getenv("OPENAI_API_KEY"))


def problem(model: str) -> str | None:
    """Why OpenAI cannot be used, or None when it is ready."""
    if not key_loaded():
        return "OPENAI_API_KEY is not set. Put it in .env (never commit it)."
    return None


def call(model: str, prompt: str, schema: dict) -> tuple[dict, int, int]:
    """(reply, tokens in, tokens out), as the Gemini client returns them. Raises OpenAIModelError."""
    why = problem(model)
    if why:
        raise OpenAIModelError(why)
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "reply", "schema": schema, "strict": False}},

        "max_completion_tokens": MAX_OUTPUT,
    }
    req = urllib.request.Request(
        API_URL, json.dumps(body).encode(),
        {"content-type": "application/json", "authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        raise OpenAIModelError(f"OpenAI refused the request ({e.code}): {e.read().decode(errors='replace')[:300]}") from None
    except (OSError, ValueError) as e:
        raise OpenAIModelError(f"OpenAI stopped answering: {type(e).__name__}: {e}") from None
    try:
        choice = d["choices"][0]
    except (KeyError, IndexError):
        raise OpenAIModelError(f"OpenAI's reply had no choices: {str(d)[:300]}") from None
    if choice.get("finish_reason") == "length":
        raise OpenAIModelError(f"{model} ran out of room before finishing its reply. Use another model or shorten the prompt.")
    try:
        reply = json.loads(choice["message"]["content"])
    except (KeyError, TypeError, ValueError):
        raise OpenAIModelError(f"{model} did not return valid JSON.") from None
    usage = d.get("usage") or {}
    return reply, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
