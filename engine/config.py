"""Model IDs. Keep in step with docs/models.md (re-check before the final sprint)."""
import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env before reading any setting; later imports would be too late for the model names below.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# Defaults that answered live on 22 Dec (see docs/models.md). The "-latest" aliases returned 404 for new keys.
ANALYSIS_MODEL = os.getenv("LG_ANALYSIS_MODEL", "gemini-3.5-flash")
GENERATION_MODEL = os.getenv("LG_GENERATION_MODEL", "gemini-3.1-flash-lite")
_BACKEND = os.getenv("LG_BACKEND", "gemini").strip().lower()
# LG_BACKEND=ollama runs every task on one free local model instead of Gemini (engine/ollama_client.py).
LOCAL = _BACKEND == "ollama"
# LG_BACKEND=openai uses OpenAI for one feature only, generating test inputs (engine/openai_client.py).
# Analysis, baseline and suggested fixes stay on Gemini either way; see generation_model() below.
OPENAI_BACKEND = _BACKEND == "openai"
# Converting code (engine/translate.py). The lighter GENERATION_MODEL is asked when this one gives no answer.
CONVERT_MODEL = os.getenv("LG_CONVERT_MODEL", "gemini-3.5-flash")
# The Copilot. When this model cannot answer, GENERATION_MODEL is asked.
CHAT_MODEL = os.getenv("LG_CHAT_MODEL", "gemini-3.5-flash")
if LOCAL:
    CONVERT_MODEL = CHAT_MODEL = ANALYSIS_MODEL = GENERATION_MODEL = os.getenv("LG_OLLAMA_MODEL", "qwen2.5-coder:7b")
BASELINE_MODEL = GENERATION_MODEL
OPENAI_MODEL = os.getenv("LG_OPENAI_MODEL", "gpt-5-nano")


def generation_model() -> str:
    """Model id for the one feature OpenAI can take over: generating test inputs (engine/generate.py)."""
    return OPENAI_MODEL if OPENAI_BACKEND else GENERATION_MODEL


# USD per 1M tokens (input, output). Fill from docs/models.md; free tier costs 0 in practice.
PRICES = {
    CHAT_MODEL: (0.30, 2.50),
    CONVERT_MODEL: (0.30, 2.50),
    ANALYSIS_MODEL: (0.30, 2.50),
    GENERATION_MODEL: (0.10, 0.40),
    OPENAI_MODEL: (0.05, 0.40),  # placeholder; fill from OpenAI's pricing page
}
if LOCAL:
    PRICES = {GENERATION_MODEL: (0.0, 0.0)}

MAX_ROUNDS = 4
MAX_ARMS_PER_CALL = 8
# Seconds to wait for one Gemini answer. The slowest good one measured took 208 (gemini-3.5-flash, a suggested fix).
GEMINI_TIMEOUT = int(os.getenv("LG_GEMINI_TIMEOUT", "240"))
# After the branch rounds: how often to ask for inputs that expose changes to the translation no test notices.
# 0 turns the whole step off, including the part that needs no model.
MUTATION_ROUNDS = int(os.getenv("LG_MUTATION_ROUNDS", "2"))

# Run the layout round (boundary and random records from the PIC clauses, no Gemini) before the Gemini rounds.
LAYOUT_ROUND = os.environ.get("LG_LAYOUT_ROUND", "1") != "0"
