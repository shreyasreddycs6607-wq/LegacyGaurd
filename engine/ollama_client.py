"""Optional local backend: a free model run by Ollama on this machine or private network, so the source code
is never sent to a cloud service. Chosen with LG_BACKEND=ollama; engine/gemini_client.py calls it."""
import copy
import ipaddress
import json
import os
import urllib.error
import urllib.request
from urllib.parse import urlsplit

LOCAL_NAMES = {"localhost", "host.docker.internal"}
MAX_OUTPUT = 8192
# No proxy: a proxy set in the environment would carry the source code off the machine.
_open = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


class LocalModelError(Exception):
    pass


def url() -> str:
    return os.getenv("LG_OLLAMA_URL", "http://localhost:11434").rstrip("/")


def is_private(address: str) -> bool:
    """True for this machine or a private network address. Any other name or address could be a cloud service."""
    host = urlsplit(address).hostname or ""
    try:
        return ipaddress.ip_address(host).is_private
    except ValueError:
        return host in LOCAL_NAMES


def pin_ids(schema: dict, items: str, field: str, ids: list[str]) -> dict:
    """The schema with one entry per id asked for, and only those ids allowed. A small model otherwise
    shortens them (B30 for B30.then), and an answer that matches no arm is lost."""
    s = copy.deepcopy(schema)
    s["properties"][items]["minItems"] = len(ids)
    s["properties"][items]["maxItems"] = 2 * len(ids)  # otherwise it can repeat entries until it runs out of room
    s["properties"][items]["items"]["properties"][field]["enum"] = ids
    return s


def problem(model: str) -> str | None:
    """Why the local model cannot be used, or None when it is ready."""
    if not is_private(url()):
        return "LG_OLLAMA_URL is not this machine or a private network address, so the code would leave it. Nothing was sent."
    cloud = f"{model} is an Ollama cloud model: it runs on another company's server. Choose a local one. Nothing was sent."
    if model.endswith("cloud"):
        return cloud
    try:
        with _open(url() + "/api/tags", timeout=5) as r:
            models = {m["name"]: m for m in json.load(r)["models"]}
    except (OSError, ValueError, KeyError) as e:
        return f"Ollama does not answer at {url()} ({type(e).__name__}). Start it, or set LG_OLLAMA_URL. In WSL, see the README."
    m = models.get(model) or models.get(model + ":latest")
    if m is None:
        return f"Ollama has no model {model}. Run: ollama pull {model}"
    if m.get("remote_host") or m.get("remote_model"):
        return cloud
    return None


def call(model: str, prompt: str, schema: dict) -> tuple[dict, int, int]:
    """(reply, tokens in, tokens out), as the Gemini client returns them. Raises LocalModelError."""
    why = problem(model)
    if why:
        raise LocalModelError(why)
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "format": schema, "stream": False,
            "think": False, "truncate": False,  # by default Ollama silently drops the part of a prompt that does not fit
            "options": {"temperature": 0.4, "num_predict": MAX_OUTPUT, "num_ctx": int(os.getenv("LG_OLLAMA_CTX", "32768"))}}
    req = urllib.request.Request(url() + "/api/chat", json.dumps(body).encode(), {"content-type": "application/json"})
    try:
        with _open(req, timeout=600) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        raise LocalModelError(f"Ollama refused the request ({e.code}): {e.read().decode(errors='replace')[:300]}") from None
    except (OSError, ValueError) as e:
        raise LocalModelError(f"Ollama stopped answering: {type(e).__name__}: {e}") from None
    if d.get("done_reason") == "length":
        raise LocalModelError(f"{model} ran out of room before finishing its reply. Raise LG_OLLAMA_CTX or use another model.")
    try:
        return json.loads(d["message"]["content"]), d.get("prompt_eval_count", 0), d.get("eval_count", 0)
    except (KeyError, ValueError):
        raise LocalModelError(f"{model} did not return valid JSON.") from None
