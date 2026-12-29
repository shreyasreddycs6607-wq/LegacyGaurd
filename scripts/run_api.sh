#!/usr/bin/env bash
# Start the API on :8000 inside WSL. The web app (npm run dev in web/) proxies /api to it.
cd "$(dirname "$0")/.."
exec ~/lg-venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000
