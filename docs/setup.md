# Setup, configuration and deployment

## Running it locally

### With Docker (simplest)

```bash
cp .env.example .env              # add your GEMINI_API_KEY
docker compose up --build
```

Then open http://localhost:8000. The database is kept in `./data` between restarts.

### On WSL Ubuntu or Linux

You need Python 3.12 or later, Node 22 or later, and GnuCOBOL 3.1.2 (`gnucobol3`) with `gcc`.

GnuCOBOL 3.1.2 is the version the checks were verified on. Ubuntu 24.04 ships it; Ubuntu 26.04 ships
3.2, which we have not verified. On Windows, a separate WSL distro works:

```bash
wsl --install -d Ubuntu-24.04
sudo apt-get update && sudo apt-get install -y gnucobol3 gcc
cobc --version      # cobc (GnuCOBOL) 3.1.2.0
```

```bash
bash scripts/setup_wsl.sh                 # installs GnuCOBOL and build tools, creates ~/lg-venv, builds the harness
cp .env.example .env              # add your GEMINI_API_KEY (never commit .env)
bash scripts/run_api.sh                   # API on http://localhost:8000, Swagger at /docs
```

In a second terminal, start the frontend:

```bash
cd web && npm install && npm run dev     # http://localhost:5173, proxies /api to :8000
```

Tests and evaluation:

```bash
~/lg-venv/bin/python -m pytest -v
~/lg-venv/bin/python eval.py             # writes eval/results.json and eval/results.md
```

To look at the UI without the backend or GnuCOBOL:

```bash
cd web && npm run dev -- --mode fixtures
```

### Signing in, accounts and the activity log

The app opens with a sign-in page. A new database gets four demo accounts, `REV001` to `REV004`, with the password `demo@123`. That
password is public, so the demo accounts show who did what in a demo and protect nothing. For real use, set `LG_DEMO_PASSWORD`
before the first start.

- **More accounts:** "Create an account" on the sign-in page asks for an ID, a password and the creation code. The code is
  `LG_CREATION_CODE`, or, when that is not set, a random one the server writes to `data/creation_code.txt` (never committed).
- **Activity** in the menu lists every action with who and when, for everybody who is signed in. "Download Excel file" saves the
  filtered lines and the history of every project. Lines are only added; the database refuses changes.
- `LG_LOGIN=0` switches sign-in off, for scripts on your own computer.

### The translations in other languages

They need their own tools; a language whose tool is missing is greyed out in the app. On Ubuntu 24.04:
`sudo apt-get install -y openjdk-21-jdk-headless golang-go rustc g++ dotnet-sdk-10.0`, and Node 22.18 or later for
TypeScript. `python -m runner.languages` compiles them all, which takes a minute or two; otherwise each is compiled the
first time it is used. The sources written by rule are then in `build/lang/<language>/programs/src/`. The
Docker image has them ready.

### Running your own code

`/api/translate` (the app has no screen for it) always works for the built-in examples and for unchanged CardDemo programs. `LG_OWN_CODE=1` in `.env` also
allows programs, and new versions, that people bring. That runs their code on your machine: it gets none of the server's
keys, limits on time, memory and output, and, where the API runs as root on Linux or WSL, a user of its own with no
network and no view of the project. A container such as Render's cannot take the network away, so leave it off there.

### Modernizing a program step by step

The Modernize screen takes one COBOL program through 24 stages, from the source to an engineer's decision: rules and their
review, conversion to Python that follows the approved rules, tests, both programs run side by side, diagnosis, corrected
versions, new inputs, approval and seven Markdown documents. Every version, result and decision is kept, and a result is
shown as out of date when something it was made from changed. It stops where an engineer has to decide.

The withdrawal example (`samples/pipeline/`) needs no model: choose the version with a planted mistake on the Code tab, run
the comparison, then use the reference. Nothing new has to be installed, and the database gets its new tables when the
server starts. Generated programs only run when the server can shut them in (Linux namespaces or a separate user, as with
`/api/translate`). `LG_WEAK_ISOLATION=1` accepts time and memory limits alone; use it on your own computer only.
Rules, risk and search come from the Knowledge workspace. A rule has one record: reviewing it on either screen counts on
both, and test results and accepted fixes go back to Knowledge. Details: [docs/archive/person2-codebase-analysis.md](archive/person2-codebase-analysis.md) and
[docs/pipeline-contracts.md](pipeline-contracts.md).

### Sample companies

`datasets/enterprise_samples/` holds three made-up companies (banking, payroll, insurance): COBOL programs, copybooks and
policies. Load one on the Knowledge screen, or start a project with one of its programs on the Modernize screen. The
Policies tab compares the limits in the code with those in the policies. A difference waits for an engineer, and a decision
never changes the program. The answers for scoring are in `datasets/evaluation_only/`, which the app does not read;
`python eval_rules.py` measures the rule extraction and writes [eval/business_rules.md](../eval/business_rules.md).

### With a local model instead of Gemini

Install [Ollama](https://ollama.com), run `ollama pull qwen2.5-coder:7b`, and set `LG_BACKEND=ollama` in `.env`.
Every task then goes to that model, at no cost, and nothing leaves the machine: addresses outside your own network and
Ollama's cloud models are refused, and it never falls back to Gemini. `LG_OLLAMA_MODEL`, `LG_OLLAMA_URL` and
`LG_OLLAMA_CTX` change the model, address and context size. A 7B model explains a program well but writes weak tests and
fixes; the measurements are in [docs/models.md](models.md).

If the API runs in WSL and Ollama on Windows, WSL cannot reach it by default. Either install Ollama inside WSL, or
put `networkingMode=mirrored` under `[wsl2]` in `%UserProfile%\.wslconfig` and run `wsl --shutdown`.

Demo switches (set in `.env`, then restart the API):
- `LG_DEBUG=1` shows the replay switch in the About panel. Without it the switch is hidden and the API refuses it.
- `LG_REPLAY=1` uses only saved replies from `cache/`. The app shows a "Replay mode" banner. With `LG_DEBUG=1` you can also turn it on from the About panel.
- `LG_SIMULATE_429=1` makes every live call return HTTP 429, so you can show the retry counter and the "Gemini quota reached - using saved replies" fallback.

## Deploying (Render)

The demo runs at https://legacyguard-cbc7.onrender.com. It deploys from `main-temp` using `render.yaml` and the `Dockerfile`.

The Docker build has three stages:
1. `node:22-slim` runs `npm ci` and `npm run build` in `web/`, with `samples/` copied in for raw source imports.
2. `ubuntu:24.04` compiles the translations in the seven other languages.
3. `python:3.12-slim-bookworm` installs `gnucobol3` (checked to be 3.1.2), `gcc` and `libc6-dev`, installs `requirements.txt`, copies the repo and the built UI, and runs `python -m runner.build --force`. The COBOL modules are compiled at image build time.

The container then starts `uvicorn api.main:app` and Render checks `/api/health`.

To run your own copy on Render:
1. Connect the repo as a Blueprint, using `render.yaml`.
2. Set `GEMINI_API_KEY` under Environment. `sync: false` in `render.yaml` keeps it out of git.
3. The free plan's disk is temporary, so `data/legacyguard.db` resets on each deploy or restart unless you attach a persistent disk.

The Render deployment is a demo host, not a production service.

Running on Google Cloud is covered in [docs/cloud-run.md](cloud-run.md). Set `GEMINI_USE_VERTEX=1` to call Gemini through Vertex AI in your own project. That path has not been tested against a live Google Cloud project yet. Google's Agent Development Kit is not used.

## Continuous integration

GitHub Actions (`.github/workflows/ci.yml`) runs on every push and on pull requests to `main`:
- **`test`:** installs `gnucobol3`, `gcc` and `libc6-dev` on Ubuntu 24.04, builds the harness, and runs `pytest -v`.
- **`web`:** runs `npm ci`, `npm run lint`, `npm test` (Vitest) and `npm run build` in `web/`.
