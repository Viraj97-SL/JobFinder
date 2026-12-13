# JobFinder: Westwatch and JobForge

A weekly UK AI/ML job-market snapshot, plus a multi-agent pipeline that finds, scores and tailors CVs for those roles.

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![Deployed on Railway](https://img.shields.io/badge/deployed%20on-Railway-0B0D0E?logo=railway&logoColor=white)
![CI](https://github.com/Viraj97-SL/JobFinder/actions/workflows/ci.yml/badge.svg)

This repository holds two systems that grew from the same idea:

- **Westwatch** is the production job. Every Wednesday it publishes a statistically careful snapshot of the UK AI/ML job market. It runs on Railway and uses no LLM.
- **JobForge** is the original LangGraph pipeline. It scouts roles, scores them against your skills, tailors a LaTeX CV per role and emails you a digest. You run it locally.

## Contents

- [What's inside](#whats-inside)
- [Westwatch](#westwatch)
- [JobForge](#jobforge)
- [Dashboards and notebooks](#dashboards-and-notebooks)
- [Configuration](#configuration)
- [Data and ethics](#data-and-ethics)
- [Project structure](#project-structure)
- [Status and roadmap](#status-and-roadmap)
- [Relationship to Odyssean](#relationship-to-odyssean)
- [Development and contributing](#development-and-contributing)
- [License](#license)

## What's inside

| Component | What it does | Where | Runs |
|---|---|---|---|
| Westwatch | Weekly UK AI/ML market snapshot, emailed | `westwatch/`, `railway.toml` | Railway cron, Wednesday 07:00 UTC |
| JobForge | Scout, score, CV-tailor and digest pipeline | `src/jobforge/`, `scripts/run_pipeline.py` | Locally, or via the root `Dockerfile` |
| Market reports | Text/JSON market analysis and LinkedIn carousel PNGs from JobForge's own database | `scripts/market_report.py`, `scripts/generate_carousel.py` | Locally |
| Visualisations | Static charts, a Streamlit dashboard and a D3 scrollytelling page | `viz/` | Locally |
| Notebook | A data-visualisation workshop notebook | `scripts/PDS_Workshop_FINAL.ipynb` | Locally |

## Westwatch

Westwatch installs the open-source [`odyssean`](https://github.com/Viraj97-SL/odyssean) toolkit in a small container and runs `odyssean run --weekly`. The code in this repo is the deployment wrapper: a Dockerfile, an entry script and the Railway config.

A run fetches postings from Adzuna, Reed and company ATS boards, deduplicates them, classifies AI/ML roles with rules, then computes open-roles counts, salary medians and skills. It builds the snapshot and sends the email. **No LLM is involved.**

```mermaid
flowchart LR
    cron["Railway cron<br/>Wed 07:00 UTC"] --> sh["westwatch-weekly<br/>(weekly.sh)"]
    sh --> map["Map Railway vars<br/>to ODYSSEAN_*"]
    map --> mig["odyssean db migrate<br/>odyssean employers seed"]
    mig --> run["odyssean run --weekly"]
    subgraph Pipeline["odyssean pipeline"]
        direction LR
        src["Adzuna, Reed,<br/>company ATS boards"] --> dd["Dedup"] --> cl["Rule-based<br/>AI/ML classifier"] --> st["Counts, salary medians,<br/>skills (n>=20 suppression)"]
    end
    run --> Pipeline
    st --> snap["Snapshot"] --> mail["Email<br/>(Resend or SMTP)"]
    run <--> pg[("Postgres")]
```

### Quickstart

Dry run with Docker, from the repository root. It uses SQLite, prepares the email and sends nothing. Pin `<tag>` to a real Odyssean tag or commit:

```bash
docker build -f westwatch/Dockerfile \
  --build-arg 'ODYSSEAN_SPEC=odyssean[postgres] @ git+https://github.com/Viraj97-SL/odyssean.git@<tag>' -t westwatch .
docker run --rm -e ODYSSEAN_SNAPSHOT_USE=noncommercial -e ODYSSEAN_EMAIL_RECIPIENTS=you@example.com \
  -e ODYSSEAN_WEEKLY_SEND=false -v westwatch-data:/data westwatch
```

Without Docker (uv):

```bash
export ODYSSEAN_DATA_DIR=./ww-data ODYSSEAN_SNAPSHOT_USE=noncommercial ODYSSEAN_EMAIL_RECIPIENTS=you@example.com
SPEC='odyssean[postgres] @ git+https://github.com/Viraj97-SL/odyssean.git@<tag>'
uv tool run --from "$SPEC" odyssean db migrate
uv tool run --from "$SPEC" odyssean run --weekly --fail-on-source-failure   # no --confirm, so nothing is sent
```

Check the variable mapping without any network call or send (prints names only, never values):

```bash
WESTWATCH_MAP_ONLY=true sh westwatch/weekly.sh
```

### Deploying on Railway

`railway.toml` builds `westwatch/Dockerfile`, runs `westwatch-weekly` on cron `0 7 * * 3` and never restarts a finished job. The image is Python 3.12 slim, runs as a non-root user (uid 10001) and installs only the base toolkit plus its `postgres` extra: no torch, ML or LLM extras.

The `ODYSSEAN_SPEC` build variable sets the toolkit version. Its default tracks a branch, so pin it to a tag or commit for reproducible deploys. The full runbook, including backups before migrations, volumes and rollback, is in [`westwatch/README.md`](westwatch/README.md). Variable mapping details are in [`westwatch/ENV_MAPPING.md`](westwatch/ENV_MAPPING.md).

Exit codes of a run: `0` success, `1` hard failure (any source, database, send or config error), `2` usage, `3` policy refusal (for example a low sample).

## JobForge

JobForge is a LangGraph state graph of four agents. It never applies to anything: it stops at tailored CVs and an email digest.

```mermaid
flowchart LR
    S["Scout<br/>fan-out to sources,<br/>dedup"] -->|new jobs| M["Matchmaker<br/>ML pre-screen,<br/>Gemini Flash scoring"]
    S -->|nothing new| D
    M -->|qualified| T["Tailor<br/>Gemini Pro rewrites<br/>LaTeX CV"]
    M -->|none qualified| D
    T --> D["Dispatcher<br/>Excel digest + email"]
    I[("Skill inventory<br/>(your ground truth)")] -.-> M
    I -.-> T
    CV[("Your master CVs<br/>+ project bank")] -.-> T
    DB[("SQLite / Postgres<br/>dedup, run history")] <-.-> S
```

- **Scout** queries its connectors (Adzuna, Reed, Wellfound, Greenhouse/Lever/Ashby, recruiter boards, funding news, startup career pages, Hacker News "Who is hiring", UK Gov Find a Job, and the LinkedIn and Indeed search proxies), then deduplicates. The cross-run dedup combines an exact hash with a MinHash LSH near-duplicate layer.
- **Matchmaker** first runs an ML pre-screen gate (`src/jobforge/ml/prescreen.py`: SBERT embeddings, BM25 and skill overlap) to drop weak matches before any LLM call. Survivors are scored by Gemini Flash on six weighted dimensions. Roles scoring at or above the match threshold (default 70) qualify.
- **Tailor** picks one of three master CV variants (`ai_engineer`, `data_scientist`, `ml_engineer`), has Gemini Pro rewrite the summary, reorder skills and select projects from your project bank, then checks the output against your skill inventory for invented skills or metrics. It compiles with `pdflatex`, falling back to `tectonic`. If neither is installed it saves the `.tex`.
- **Dispatcher** writes an Excel digest and emails it with the CVs attached, using SMTP or Resend.

Sponsorship handling is part of scoring: roles that mention visa sponsorship get a boost, "citizens only" roles a small penalty, and employers can be cross-checked against the Home Office register of licensed sponsors. These weights and the visa context are configurable in `src/jobforge/config/settings.py` and written for one specific user, so review them before use.

### Quickstart

```bash
git clone https://github.com/Viraj97-SL/JobFinder.git
cd JobFinder
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Create a `.env` in the repo root (see [Configuration](#configuration)); at minimum `GEMINI_API_KEY`. Then:

```bash
python scripts/run_pipeline.py --scout-only   # test the sources only; no CVs needed
python scripts/run_pipeline.py --dry-run      # run everything but send no email
python scripts/run_pipeline.py                # full run
```

For Matchmaker and Tailor you first need your own CV data, described next.

### Bring your own CV data

JobForge needs your CV material, and none of it ships with the repo. These paths are git-ignored on purpose, so personal data is never committed:

| Path | What to put there |
|---|---|
| `data/master_cvs/ai_engineer.tex` | Your master CV as LaTeX, AI-engineer flavour |
| `data/master_cvs/data_scientist.tex` | Data-scientist flavour |
| `data/master_cvs/ML_engineer.tex` | ML-engineer flavour (note the capitals) |
| `data/data_bank/projects.tex` | A bank of project entries the Tailor can pick from |
| `data/skill_inventory.json` | Structured ground truth of your skills, roles, projects and metrics |
| `data/candidate_profile.md` | Your private candidate context for the Matchmaker prompt (see below) |

Generate the inventory with `python scripts/extract_skill_inventory.py`. Despite its docstring, it does not parse your CVs. It writes whatever `build_inventory()` returns, which is hand-written Python using the models in `src/jobforge/models/cv.py`. Edit that function to describe yourself before you run it. The Tailor treats the inventory as the only permitted source of facts.

The Matchmaker prompt takes its personal context from `data/candidate_profile.md`: education, work history, visa stance, commute location and a transferable-skills mapping. Copy `data/candidate_profile.example.md` (a fictional profile) to that path and edit it. The real file is git-ignored. If it is missing, JobForge uses the example and logs a `candidate_profile.example_in_use` warning. Override the location with `CANDIDATE_PROFILE_PATH`. Set `CV_FILENAME_PREFIX` to name tailored CVs, and `VISA_STATUS` / `VISA_EXPIRY_DATE` for visa context. If you keep your own inventory builder in `scripts/my_skill_inventory.py`, it is git-ignored too.

Install a LaTeX engine (TeX Live or MiKTeX for `pdflatex`, or `tectonic`) to get PDFs. The root `Dockerfile` bundles TeX Live; `docker-compose.yaml` defines a full run and a `scout-test` profile.

### Market reports from your own database

JobForge's scraped data feeds a no-LLM market analysis. `MarketReport` (`src/jobforge/models/report.py`) is a schema-validated report covering week-over-week deltas, skill trends, role and seniority segmentation, salary percentiles and geography. A validation gate withholds figures that fail sample-size, divergence or render checks.

```bash
python scripts/market_report.py            # text summary
python scripts/market_report.py --json     # schema-validated JSON
python scripts/market_report.py --days 30  # lookback window (default 90)
python scripts/market_report.py --archive  # archive this week's report
python scripts/generate_carousel.py path/to/MarketReport.json --outdir outputs/carousel/
```

## Dashboards and notebooks

- `viz/` is a data-visualisation workshop experiment. It has static chart scripts for matplotlib/seaborn, Plotly, Altair and Bokeh, a Streamlit dashboard (`streamlit run viz/dashboard.py`) and a D3 scrollytelling page in `viz/story/` (serve it with `python -m http.server`). It reads exports from `data/exports/`, which is git-ignored and produced by `scripts/export_for_viz.py` from a separate database (`JOBFORGE_VIZ_DB_URL`). See [`viz/README.md`](viz/README.md).
- `scripts/PDS_Workshop_FINAL.ipynb` is the workshop notebook.
- `scripts/basic_dashboard.py`, `enhanced_basic_dashboard.py` and `final_cool_dashboard.py` are small Streamlit workshop demos on synthetic data. They are not part of either pipeline.
- `scripts/generate_report.py` builds a `.docx` project report (needs `python-docx`).

## Configuration

### Westwatch (Railway variables)

`weekly.sh` maps the variables below onto `ODYSSEAN_*` names, only where the `ODYSSEAN_*` name is unset, so an explicit `ODYSSEAN_*` value always wins.

| Variable | Maps to / effect |
|---|---|
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | `ODYSSEAN_SOURCES_ADZUNA_APP_ID`, `..._APP_KEY`; a present key enables the source |
| `REED_API_KEY` | `ODYSSEAN_SOURCES_REED_API_KEY` |
| `DATABASE_URL` | `ODYSSEAN_DATABASE_URL` (Postgres; plain `postgres://` and `postgresql://` are accepted) |
| `RESEND_API_KEY` | `ODYSSEAN_EMAIL_RESEND_API_KEY`, transport `resend` (preferred when present) |
| `SMTP_USER`, `SMTP_PASSWORD` | SMTP transport via Gmail defaults (`smtp.gmail.com`, 587, `starttls`); used when there is no Resend key |
| `EMAIL_FROM` | `ODYSSEAN_EMAIL_SENDER` (falls back to `SMTP_USER` for SMTP) |
| `RECIPIENT_EMAIL` | `ODYSSEAN_EMAIL_RECIPIENTS` (comma-separated) |
| `GEMINI_API_KEY` | Enables Gemini only if `google-genai` is installed; the default image omits it, so the LLM stays off |
| `ODYSSEAN_SNAPSHOT_USE` | Defaults to `noncommercial` in `weekly.sh`; this makes the non-commercial sources eligible |
| `ODYSSEAN_WEEKLY_SEND` | Default `true`. `false` prepares the email without sending (dry run) |
| `WESTWATCH_MIGRATE` | Default `true`. `false` skips `odyssean db migrate`, so you can back up first and migrate by hand |
| `WESTWATCH_MAP_ONLY` | `true` prints the resolved `ODYSSEAN_*` variable names and exits |
| `ODYSSEAN_SPEC` | Build argument: pip/uv requirement for the toolkit. Pin to a tag or commit |
| `ODYSSEAN_DATABASE_URL` | Set directly to bypass the `DATABASE_URL` mapping |

Sending is guarded: with send on, the script refuses to run without recipients or if `ODYSSEAN_EMAIL_DRY_RUN` is not `false`, and it passes `--confirm` to the run.

### JobForge (`.env`)

Settings are read by Pydantic Settings in `src/jobforge/config/settings.py`. The repo does not ship a `.env.example`, so create `.env` yourself. Defaults are in that file.

| Key | Purpose |
|---|---|
| `GEMINI_API_KEY` | Required. Google Gemini |
| `LLM_FAST_MODEL`, `LLM_DEEP_MODEL` | Scoring and CV-tailoring models |
| `LLM_COST_CAP_USD` | Cost ceiling per run (default 2.00) |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `REED_API_KEY` | Job APIs |
| `TAVILY_API_KEY`, `SERPAPI_KEY` | Search backends for the Wellfound, LinkedIn and Indeed proxies and for ATS/funding discovery |
| `MATCH_THRESHOLD` | Qualifying score (default 70) |
| `ML_PRESCREEN_ENABLED`, `ML_PRESCREEN_THRESHOLD` | Pre-screen gate (default on, 0.30) |
| `MAX_CVS_PER_RUN` | Tailor only the top N by score (default 20) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | SMTP email |
| `RESEND_API_KEY`, `EMAIL_FROM`, `RECIPIENT_EMAIL` | Resend email and recipient |
| `VISA_*` | Visa-context scoring (for example `VISA_PRIORITISE_SPONSORING`) |
| `DATABASE_URL` | Defaults to local SQLite at `data/jobforge.db`; Postgres URLs are normalised for asyncpg |
| `CHROMA_DB_DIR` | Vector store for the Tailor's RAG examples |

## Data and ethics

- **Source terms.** Westwatch uses Adzuna and Reed data for non-commercial purposes only. This is enforced through `ODYSSEAN_SNAPSHOT_USE=noncommercial`; if it is unset the toolkit fails closed and excludes those sources. If you use this code commercially, check each source's terms and change that setting deliberately.
- **Small-sample suppression.** Westwatch suppresses any cell with fewer than 20 postings (n<20). JobForge's analytics apply similar minimum-sample rules, for example salary-vs-skill premiums below n=15 are withheld.
- **No LinkedIn or Indeed scraping in Westwatch.** Its sources are the Adzuna and Reed APIs and company ATS boards.
- **What JobForge's LinkedIn and Indeed connectors do.** They do not log in to or crawl those sites. `linkedin_proxy` runs web searches through Tavily and `indeed_proxy` queries SerpAPI's Google Jobs endpoint, so you get whatever those search APIs return, under their terms. Both are low-priority, supplementary sources with small daily quotas, and are skipped when no key is set. JobForge does also fetch some public pages directly (startup career pages, recruiter boards, the best-effort UK Gov Find a Job connector, public ATS JSON endpoints and the Hacker News API). Respect each site's terms and robots rules before using those connectors.
- **No personal data in the repo.** Your CVs, project bank and skill inventory live in git-ignored paths. `.env`, local databases, `outputs/` and `data/exports/` are git-ignored as well. Never commit API keys; use Railway variables or a local `.env`.
- **Human in the loop.** JobForge generates CVs and a digest. It never submits an application.

## Project structure

```text
.
├── westwatch/              Production: Dockerfile, weekly.sh, runbook, env mapping
├── railway.toml            Railway: Westwatch image, cron 0 7 * * 3
├── src/jobforge/
│   ├── agents/             orchestrator.py plus scout/, matchmaker/, tailor/, dispatcher/
│   ├── connectors/         Adzuna, Reed, ATS, career pages, proxies, HN, sponsor register, ...
│   ├── ml/prescreen.py     SBERT + BM25 + skill-overlap gate
│   ├── analytics/          Market analyzer, trends, role classifier, validation gate
│   ├── memory/             Dedup store, run history, RAG store
│   ├── models/             Pydantic models (jobs, scoring, CV, state, report)
│   ├── reporting/          Email summary, carousel slides
│   ├── config/             settings.py and LLM prompts
│   └── utils/              Salary parser, geography, cost tracker, logging
├── scripts/                run_pipeline.py, market_report.py, generate_carousel.py,
│                           extract_skill_inventory.py, export_for_viz.py, workshop demos, notebook
├── viz/                    Charts, Streamlit dashboard, scrollytelling story
├── data/                   startup_watchlist.yaml, uk_postcode_areas.json
│                           (git-ignored: master_cvs/, data_bank/, skill_inventory.json)
├── tests/                  Pytest suite
├── Dockerfile              JobForge image (with TeX Live)
├── docker-compose.yaml     JobForge run and scout-test profile
└── .github/workflows/      CI
```

## Status and roadmap

- **Westwatch** is the production service and the only thing deployed on Railway. It replaced the JobForge daily cron. To roll back, revert the commit that changed `railway.toml`; the root `Dockerfile` and `scripts/run_pipeline.py` are still here for that.
- **JobForge** is feature-complete as a local tool. Its upgrade plan (analytics depth, dedup and salary quality, new insights, report pipeline, hardening) has been delivered.
- **Known rough edges.** The UK Gov Find a Job connector is a best-effort placeholder: DWP offers no public API and the current site is bot-protected, so it may return nothing. `extract_skill_inventory.py` is hand-curated rather than a CV parser. The repo has no `.env.example` and no `LICENSE` file yet.
- **Next.** Pin Westwatch to an Odyssean release tag. A fuller list of ideas is not tracked in this repo.

## Relationship to Odyssean

[Odyssean](https://github.com/Viraj97-SL/odyssean) is the standalone open-source toolkit behind Westwatch. It owns the data pipeline, the snapshot and the `odyssean` CLI. This repo owns only the deployment: the image, the variable mapping, the Railway schedule and the runbook. JobForge predates Odyssean and shares nothing with it except the Postgres instance on Railway, where their table names do not collide.

## Development and contributing

CI (`.github/workflows/ci.yml`) runs on Python 3.11: ruff in informational mode, then pytest with a 70% coverage gate on `analytics/` and `memory/`. Run the same locally:

```bash
pip install -e ".[dev]"
ruff check src/ tests/
pytest --cov=src/jobforge/analytics --cov=src/jobforge/memory --cov-fail-under=70
```

There is no `CONTRIBUTING.md`. Issues and pull requests are welcome; please keep personal data and secrets out of commits and include tests for behaviour changes. One quirk worth knowing: some tests import `jobforge.X` and others `src.jobforge.X`, which load as separate modules, so keep a test file consistent within itself.

## License

`pyproject.toml` declares the MIT license. The repository does not yet contain a `LICENSE` file.
