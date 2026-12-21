"""Model IDs. Keep in step with docs/models.md (re-check before the final sprint)."""
import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env before reading any setting; later imports would be too late for the model names below.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# "-latest" aliases point at the current Flash / Flash-Lite models in the Gemini API.
# Pin exact IDs here once docs/models.md is filled in from AI Studio.
ANALYSIS_MODEL = os.getenv("LG_ANALYSIS_MODEL", "gemini-flash-latest")
GENERATION_MODEL = os.getenv("LG_GENERATION_MODEL", "gemini-flash-lite-latest")
BASELINE_MODEL = GENERATION_MODEL

# USD per 1M tokens (input, output). Fill from docs/models.md; free tier costs 0 in practice.
PRICES = {
    ANALYSIS_MODEL: (0.30, 2.50),
    GENERATION_MODEL: (0.10, 0.40),
}

MAX_ROUNDS = 4
MAX_ARMS_PER_CALL = 8
