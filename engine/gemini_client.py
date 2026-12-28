"""The only place that talks to a model: Gemini, or a local one when LG_BACKEND=ollama. Cache, replay, bounded
retries, call log."""
import hashlib
import json
import os
import random
import re
import time
from pathlib import Path

from dotenv import load_dotenv

from engine import config, db, ollama_client, openai_client
from engine.guard import detect, policy

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache"
load_dotenv(ROOT / ".env")

MAX_RETRIES = 4
# A model can repeat records without end. No reply here needs more than this, thinking included.
MAX_OUTPUT_TOKENS = 32768
CUT_OFF = 200  # RetryableError code for a reply that arrived but is not complete JSON
ONE_RETRY = (CUT_OFF, 504)  # these already took minutes
sleep = time.sleep  # patched in tests


class GeminiUnavailable(Exception):
    pass


class PolicyBlocked(GeminiUnavailable):
    """The privacy settings keep this request here. Callers treat it as a model that does not answer."""


class ReplayMiss(Exception):
    pass


class RetryableError(Exception):
    def __init__(self, code: int, msg: str = ""):
        super().__init__(msg or f"HTTP {code}")
        self.code = code


def _asked_wait(message: str) -> float:
    """Seconds Gemini asks to wait when the per-minute limit is hit (up to a minute), else 0. Retrying sooner is
    refused again, and a used-up daily quota is not worth waiting for."""
    m = re.search(r"retry in ([\d.]+)s", message)
    return min(float(m[1]) + 1, 65) if m and "per minute" in message else 0


def provider(task: str = "") -> str:
    """Who answers a task: the name shown in logs and on screen. Only the "generate" task (test inputs)
    ever moves to OpenAI; every other task's answer here is unaffected by LG_BACKEND=openai."""
    if config.LOCAL:
        return "Ollama"
    if config.OPENAI_BACKEND and task == "generate":
        return "OpenAI"
    return "Gemini"


def destination(task: str = "") -> str:
    """Where a request goes, for engine/guard/policy.py. Only an address on a private network counts as local."""
    if config.LOCAL:
        return "local" if ollama_client.is_private(ollama_client.url()) else "ollama"
    if config.OPENAI_BACKEND and task == "generate":
        return "openai"
    return "vertex" if use_vertex() else "gemini"


def backend_problem() -> str | None:
    """Why the chosen backend cannot answer right now, or None. Never a reason to use the other backend."""
    if config.LOCAL:
        return ollama_client.problem(config.GENERATION_MODEL)
    return None if key_loaded() else "API key missing"


def use_vertex() -> bool:
    """True when Gemini runs through Vertex AI in the client's own Google Cloud project."""
    return os.getenv("GEMINI_USE_VERTEX", "0") == "1"


def key_loaded() -> bool:
    if use_vertex():
        return bool(os.getenv("GOOGLE_CLOUD_PROJECT"))  # Vertex uses project auth, not an API key
    return bool(os.getenv("GEMINI_API_KEY"))


def make_client(genai_module=None):
    """Build the google-genai client: AI Studio key by default, Vertex AI when GEMINI_USE_VERTEX=1."""
    if genai_module is None:
        from google import genai as genai_module
    if use_vertex():
        return genai_module.Client(vertexai=True, project=os.environ["GOOGLE_CLOUD_PROJECT"],
                                   location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"))
    return genai_module.Client(api_key=os.environ["GEMINI_API_KEY"])


def replay_mode() -> bool:
    return os.getenv("LG_REPLAY", "0") == "1"


def set_replay(on: bool) -> None:
    os.environ["LG_REPLAY"] = "1" if on else "0"


def _real_client():
    from google import genai
    from google.genai import errors

    client = make_client(genai)

    def call(model: str, prompt: str, schema: dict, timeout: int | None = None) -> tuple[dict, int, int]:
        timeout = timeout or config.GEMINI_TIMEOUT
        try:
            resp = client.models.generate_content(
                model=model, contents=prompt,
                config={"http_options": {"timeout": timeout * 1000},
                        "response_mime_type": "application/json", "response_json_schema": schema,
                        "temperature": 0.4, "max_output_tokens": MAX_OUTPUT_TOKENS})
        except errors.APIError as e:
            if e.code == 429 or (e.code or 0) >= 500:
                raise RetryableError(e.code, e.message or str(e)) from None
            raise GeminiUnavailable(f"Gemini rejected the request ({e.code}): {e.message}") from None
        except Exception as e:
            if not type(e).__module__.startswith("http"):  # httpx, httpx2 or httpcore: whichever the SDK uses
                raise
            slow = "Timeout" in type(e).__name__
            raise RetryableError(504 if slow else 503, f"no answer within {timeout} s" if slow
                                 else f"the connection failed ({type(e).__name__})") from None
        try:
            reply = json.loads(resp.text)
        except (TypeError, ValueError):  # no text, or cut off at the output limit: another try usually works
            raise RetryableError(CUT_OFF, "the reply was empty or cut off") from None
        u = resp.usage_metadata
        return (reply, getattr(u, "prompt_token_count", 0) or 0,
                getattr(u, "candidates_token_count", 0) or 0)

    return call


def _local_client(model: str, prompt: str, schema: dict, timeout: int | None = None) -> tuple[dict, int, int]:
    try:
        return ollama_client.call(model, prompt, schema)
    except ollama_client.LocalModelError as e:
        raise GeminiUnavailable(str(e)) from None


def _openai_remote_client(model: str, prompt: str, schema: dict) -> tuple[dict, int, int]:
    try:
        return openai_client.call(model, prompt, schema)
    except openai_client.OpenAIModelError as e:
        raise GeminiUnavailable(str(e)) from None


_client = None  # set to a fake in tests


def _get_client(task: str):
    global _client
    # OpenAI only ever stands in for this one feature; every other task keeps using _client below,
    # so analysis, baseline and suggested fixes are never affected by LG_BACKEND=openai.
    if task == "generate" and config.OPENAI_BACKEND:
        return _openai_remote_client
    if _client is None and config.LOCAL:
        _client = _local_client
    if _client is None:
        if not key_loaded():
            raise GeminiUnavailable("No Gemini credentials: set GEMINI_API_KEY, or GEMINI_USE_VERTEX=1 with GOOGLE_CLOUD_PROJECT.")
        _client = _real_client()
    return _client


def _log(task, model, tin, tout, latency, hit, retries, error, sha):
    db.execute("INSERT INTO gemini_calls (task, model, tokens_in, tokens_out, latency_ms, cache_hit,"
               " retries, error, prompt_sha256) VALUES (?,?,?,?,?,?,?,?,?)",
               (task, model, tin, tout, latency, int(hit), retries, error, sha))


def _what_now(code: int, last: str) -> str:
    """Advice that fits the failure: only a 429 is about the quota."""
    if code != 429:
        return "This is a fault or an overload on the model's side, not your quota. Try again in a minute."
    if "per day" in last:
        return "Today's free quota for this model is used up. It resets at midnight Pacific time."
    return "The model's rate limit is reached. Try again in a minute, or turn on replay mode."


def call_json(task: str, prompt: str, schema: dict, model: str, on_event=None, most_retries: int | None = None, timeout: int | None = None) -> dict:
    """Return Gemini's JSON reply. on_event(str) receives retry / fallback messages. most_retries and timeout (seconds
    for one answer) replace MAX_RETRIES and GEMINI_TIMEOUT where somebody is waiting."""
    most, extra = MAX_RETRIES if most_retries is None else most_retries, {"timeout": timeout} if timeout else {}
    emit = on_event or (lambda m: None)
    try:
        prompt, masked, shared = policy.gate(task, prompt, destination(task), provider(task), model)
    except policy.Blocked as e:
        _log(task, model, 0, 0, 0, False, 0, "kept here by the privacy settings", None)
        raise PolicyBlocked(str(e)) from None
    if masked:
        emit(f"Masked before sending: {len(masked)} secrets or personal values.")
    sha = hashlib.sha256((model + prompt).encode()).hexdigest()
    path = CACHE / f"{sha}.json"
    simulate = os.getenv("LG_SIMULATE_429", "0") == "1"

    def from_cache(reason: str):
        data = json.loads(path.read_text())
        _log(task, model, data.get("tokens_in", 0), data.get("tokens_out", 0), 0, True, 0, reason, sha)
        return detect.unmask(data["reply"], masked)

    if path.exists() and shared and not simulate:
        return from_cache(None)
    if replay_mode() and not simulate:
        _log(task, model, 0, 0, 0, False, 0, "replay_miss", sha)
        raise ReplayMiss("Replay mode is on and there is no saved Gemini reply for this request.")

    retries, t0, last = 0, time.perf_counter(), ""
    while True:
        try:
            if simulate:
                raise RetryableError(429, "simulated quota exhausted (LG_SIMULATE_429=1)")
            reply, tin, tout = _get_client(task)(model, prompt, schema, **extra)
            break
        except RetryableError as e:
            last = f"HTTP {e.code}: {e}"
            if retries >= (0 if "per day" in last else min(most, 1) if e.code in ONE_RETRY else most):  # a used-up day does not come back
                _log(task, model, 0, 0, int((time.perf_counter() - t0) * 1000), False, retries, last, sha)
                if path.exists() and shared:
                    emit("Gemini quota reached - using saved replies")
                    return from_cache("fallback_after_retries")
                raise GeminiUnavailable(
                    f"{provider(task)} gave no usable answer after {retries} retries ({last}). "
                    + _what_now(e.code, last))
            delay = max(min(2 ** retries + random.uniform(0, 0.5), 20), _asked_wait(str(e)))
            retries += 1
            emit(f"{provider(task)} returned {e.code}; retry {retries}/{most} in {delay:.1f}s")
            sleep(delay)
        except GeminiUnavailable as e:
            _log(task, model, 0, 0, int((time.perf_counter() - t0) * 1000), False, retries, str(e), sha)
            raise
    latency = int((time.perf_counter() - t0) * 1000)
    if shared:  # the reply of a private project is never written to the cache that every project reads
        CACHE.mkdir(exist_ok=True)
        path.write_text(json.dumps({"task": task, "model": model, "reply": reply,
                                    "tokens_in": tin, "tokens_out": tout}))
    _log(task, model, tin, tout, latency, False, retries, None, sha)
    return detect.unmask(reply, masked)


def calls_today() -> int:
    return db.query("SELECT COUNT(*) AS n FROM gemini_calls WHERE cache_hit=0 AND error IS NULL"
                    " AND date(ts)=date('now')")[0]["n"]
