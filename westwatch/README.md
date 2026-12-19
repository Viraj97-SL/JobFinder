# Westwatch: production runbook

Westwatch is the weekly UK AI/ML job-market snapshot, produced by the open-source `odyssean`
toolkit. It replaces the old JobForge weekly job as the single Railway cron service.

| File | Purpose |
|---|---|
| `Dockerfile` | python 3.12 slim, non-root (uid 10001), uv; installs `ODYSSEAN_SPEC`. |
| `weekly.sh` | Entry point: guards, `odyssean db migrate`, `odyssean run --weekly`. |
| `ENV_MAPPING.md` | Existing variables to `ODYSSEAN_*`. |

## `ODYSSEAN_SPEC`

The Dockerfile default is `odyssean[postgres] @ git+https://github.com/Viraj97-SL/odyssean.git@feat/SPEC-001-core-engine`,
overridable by the `ODYSSEAN_SPEC` Railway variable. That tracks a branch, so pin it to a tag or full
commit once a release is cut, so a toolkit change is a deliberate redeploy:

```
odyssean[postgres] @ git+https://github.com/Viraj97-SL/odyssean.git@v0.1.0
```

The base install plus `postgres` only: no torch, ML, CV or LLM extras. If the variable is set but
empty the build fails and says to unset it or set the spec above.

## Railway setup

Westwatch is the single cron service. The root `railway.toml` points at `westwatch/Dockerfile` with
cron `0 7 * * 3` and start command `westwatch-weekly`. The existing Railway variables are reused as
they are (see `ENV_MAPPING.md`); no variable needs to be added for the install, because
`ODYSSEAN_SPEC` has a default. Set `ODYSSEAN_SNAPSHOT_USE=noncommercial` only if the snapshot is a
non-commercial publication.

Odyssean shares the old pipeline's Postgres. Its tables (`employer`, `job`, `job_enrichment`,
`raw_posting`, `reject`, `run`, `run_lock`, `source_status`, `sponsor`, `dedup_merge`,
`alembic_version`) do not collide with the old ones (`seen_jobs`, `run_history`, `score_history`,
`score_cache`, `job_analytics`, `market_report_archive`). Odyssean has no schema setting, so if a
future collision appears use a dedicated database. Take a backup before the first deploy.

Persistent output is optional (the email carries the snapshot and the database holds the data). For
the snapshot files, attach a volume at `/data`; the image runs as uid 10001, so if Railway mounts
it root-owned you may need `RAILWAY_RUN_UID=0` (verify in the Railway docs).

Rollback: revert the commit that changed the root `railway.toml`; the old `Dockerfile` and
`scripts/run_pipeline.py` are still in the repo.

Exit codes: 0 success, 1 hard failure (any source failed, DB, send, config), 2 usage, 3 policy refusal
(low sample, validation gate). See odyssean's `docs/runbooks/weekly-run.md`.

## One email per week

Railway starts the job on every deploy as well as on its Wednesday schedule. So that a deploy does
not email a week twice, `westwatch/sent_guard.py` records each emailed week in the database
(table `westwatch.sent_week`, outside odyssean's schema). A run for a week already recorded still
runs the pipeline and builds the snapshot, but sends nothing. If the guard cannot reach the
database it refuses to send. To send a week again on purpose, delete its row:
`DELETE FROM westwatch.sent_week WHERE week = '2026-W51';`

## Database snapshot before migrate (SPEC-001 section 12)

Odyssean snapshots SQLite itself before migrating, but NOT PostgreSQL: migrations are forward-only.
Before any deploy that raises `ODYSSEAN_SPEC` to a version with new migrations:

1. Take a Railway Postgres backup (Backups tab) or run `pg_dump "$DATABASE_PUBLIC_URL" -Fc -f westwatch-$(date +%F).dump` locally.
2. Then deploy. For extra caution set `WESTWATCH_MIGRATE=false`, run `odyssean db migrate` once by hand
   after the backup (for example `railway run`), then set it back to `true`.
3. Restore, if needed, with `pg_restore --clean --if-exists -d <url> <dump>`.

## Local dry run

Docker (needs the daemon; `ODYSSEAN_SPEC` is required, build from the repository root):

```bash
docker build -f westwatch/Dockerfile \
  --build-arg 'ODYSSEAN_SPEC=odyssean[postgres] @ git+https://github.com/Viraj97-SL/odyssean.git@<tag>' -t westwatch .
docker run --rm -e ODYSSEAN_SNAPSHOT_USE=noncommercial -e ODYSSEAN_EMAIL_RECIPIENTS=you@example.com -e ODYSSEAN_WEEKLY_SEND=false \
  -v westwatch-data:/data westwatch          # SQLite, email prepared, nothing sent
```

No Docker (uv; set the same variables, SQLite lives under the data dir):

```bash
export ODYSSEAN_DATA_DIR=./ww-data ODYSSEAN_SNAPSHOT_USE=noncommercial ODYSSEAN_EMAIL_RECIPIENTS=you@example.com
SPEC='odyssean[postgres] @ git+https://github.com/Viraj97-SL/odyssean.git@<tag>'
uv tool run --from "$SPEC" odyssean db migrate
uv tool run --from "$SPEC" odyssean run --weekly --fail-on-source-failure   # no --confirm: no send
```

Or run `sh westwatch/weekly.sh` with `odyssean` on PATH (a venv with the spec installed).
