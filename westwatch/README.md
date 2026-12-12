# Westwatch: shadow deployment runbook (PLAN-001 T81 to T83)

Westwatch is the weekly UK AI/ML job-market snapshot, produced by the open-source `odyssean`
toolkit. This folder is self-contained: it runs as a SECOND Railway service in the existing project
and leaves the old weekly job (root `Dockerfile`, `railway.toml`, `scripts/`, `src/`) untouched.

| File | Purpose |
|---|---|
| `Dockerfile` | python 3.12 slim, non-root (uid 10001), uv; installs `ODYSSEAN_SPEC`. |
| `weekly.sh` | Entry point: guards, `odyssean db migrate`, `odyssean run --weekly`. |
| `railway.toml` | Config-as-code for the second service, cron `0 7 * * 3`, never restart. |
| `ENV_MAPPING.md` | Old variables to `ODYSSEAN_*`. |

## Pinning `ODYSSEAN_SPEC`

The build fails if `ODYSSEAN_SPEC` is unset. Always pin to a release tag or a full commit hash, never
a branch, so a shadow run is reproducible and a toolkit change is a deliberate redeploy:

```
odyssean[postgres] @ git+https://github.com/<owner>/odyssean@v0.1.0
odyssean[postgres] @ git+https://github.com/<owner>/odyssean@<40-char-commit>
```

The public repo URL is not known yet; fill it in once the repository exists. The base install plus
`postgres` only: no torch, ML, CV or LLM extras.

## Shadow mode

Email goes ONLY to the maintainer. Set `ODYSSEAN_EMAIL_RECIPIENTS` to one address.
`weekly.sh` refuses to send (exit 1) if sending is on and the list is empty or has a comma. Sending
needs both `ODYSSEAN_WEEKLY_SEND=true` and `ODYSSEAN_EMAIL_DRY_RUN=false`; either alone prepares the
email without sending. Nothing is posted anywhere else. Odyssean has no setting for a subject
marker, so shadow emails read "UK AI/ML Jobs Weekly, <week>" like the real thing; they arrive only
in the maintainer's mailbox, so use a mail filter on the sender address. A `[shadow]` subject prefix is a
follow-up in odyssean, deliberately not done here.

## Railway setup (maintainer, in the dashboard)

1. In the existing project add a new PostgreSQL service (the new service's own database). Never use the old one.
2. Add a service from the GitHub repo of the old project, branch `westwatch`. In Settings, set the
   config-as-code path to `westwatch/railway.toml`. Confirm the old service still points at the root `railway.toml`.
3. Set the variables listed in `railway.toml` and `ENV_MAPPING.md`. First deploy: `ODYSSEAN_WEEKLY_SEND=false`,
   `ODYSSEAN_EMAIL_DRY_RUN=true`, `WESTWATCH_MODE=shadow`, `ODYSSEAN_DATABASE_URL=${{<NewPostgres>.DATABASE_URL}}`.
4. Persistent output is optional (the email carries the snapshot and the database holds the data). For
   the snapshot files, attach a volume at `/data`; the image runs as uid 10001, so if Railway mounts
   it root-owned you may need `RAILWAY_RUN_UID=0` (verify in the Railway docs).
5. Trigger one manual run and read the logs; the exit code is the health signal.

Exit codes: 0 success, 1 hard failure (any source failed, DB, send, config), 2 usage, 3 policy refusal
(low sample, validation gate). See odyssean's `docs/runbooks/weekly-run.md`.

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
  --build-arg 'ODYSSEAN_SPEC=odyssean[postgres] @ git+https://github.com/<owner>/odyssean@<tag>' -t westwatch .
docker run --rm -e ODYSSEAN_SNAPSHOT_USE=noncommercial -e ODYSSEAN_EMAIL_RECIPIENTS=you@example.com \
  -v westwatch-data:/data westwatch          # SQLite, email prepared, nothing sent
docker build -f westwatch/Dockerfile -t westwatch .   # fails fast: ODYSSEAN_SPEC is required
```

No Docker (uv; set the same variables, SQLite lives under the data dir):

```bash
export ODYSSEAN_DATA_DIR=./ww-data ODYSSEAN_SNAPSHOT_USE=noncommercial ODYSSEAN_EMAIL_RECIPIENTS=you@example.com
SPEC='odyssean[postgres] @ git+https://github.com/<owner>/odyssean@<tag>'
uv tool run --from "$SPEC" odyssean db migrate
uv tool run --from "$SPEC" odyssean run --weekly --fail-on-source-failure   # no --confirm: no send
```

Or run `sh westwatch/weekly.sh` with `odyssean` on PATH (a venv with the spec installed).

## T82 shadow period checklist (calendar-bound)

- [ ] Weeks 1 and 2: each run is clean (SPEC-001 section 12): exit 0; no validation-gate failure; run
  report shows every default-on allowlisted source ok, or degraded with a documented reason; all
  FR-38/FR-40 checks passed; manifest produced. Two CONSECUTIVE clean runs; a failure resets the count.
- [ ] Per run, archive the run report and manifest (`odyssean report last`, snapshot manifest).
- [ ] Side by side: compare the shadow email with the old email of the same week (totals, top skills,
  salary percentiles, location split, sources). Explain each difference (source mix, dedup, salary
  normalisation) in a note; none left unexplained.
- [ ] Draft the source-mix change note for the methodology post (series break disclosed).
- [ ] [STOP] Maintainer reviews and records approval. Do not proceed to T83 without it.

## T83 cutover and rollback checklist [STOP: maintainer approval needed]

Cutover (after the maintainer approves T82):
- [ ] [STOP] Approval recorded for cutover.
- [ ] Take a Postgres backup of Westwatch's database.
- [ ] Set `ODYSSEAN_EMAIL_RECIPIENTS` to the real distribution and `WESTWATCH_MODE=live` (the one-recipient guard stops applying); set `ODYSSEAN_EMAIL_DRY_RUN=false`, `ODYSSEAN_WEEKLY_SEND=true`.
- [ ] Switch the LinkedIn draft source to the Westwatch snapshot.
- [ ] Disable the old cron (pause the old service; do NOT delete it). Keep it paused for four weeks.
- [ ] Publish the methodology note disclosing the series break with the first live snapshot.

Rollback (rehearse once before cutover):
- [ ] Disable the Westwatch cron (remove `cronSchedule` or pause the service).
- [ ] Re-enable the old service's cron (`0 7 * * 3`) and trigger it once to confirm it still runs.
- [ ] Westwatch's database is separate; nothing to undo in the old DB. Restore from the pre-migrate backup only if Westwatch is kept.
