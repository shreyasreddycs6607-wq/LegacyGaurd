#!/usr/bin/env bash
# One-time setup inside WSL Ubuntu. Run: bash scripts/setup_wsl.sh
set -e
cd "$(dirname "$0")/.."
sudo apt update
sudo apt install -y gnucobol build-essential python3-venv python3-pip
cobc --version | head -1
python3 -m venv ~/lg-venv
~/lg-venv/bin/pip install -q -r requirements.txt
[ -f .env ] || cp .env.example .env
~/lg-venv/bin/python -m runner.build --force
echo "Setup done. Put your Gemini key in .env, then: bash scripts/run_api.sh"
