#!/bin/sh
# Westwatch weekly entry point (adapted from odyssean's docker/weekly.sh).
# Migrate, seed employers, run the pipeline, build the snapshot, then prepare or send the email.
# Exit codes are those of `odyssean run --weekly`: 0 ok, 1 hard failure, 2 usage, 3 policy refusal.
#
# Shadow mode (default, WESTWATCH_MODE=shadow): the email may only go to ONE recipient (the
# maintainer). A recipient list with a comma, or an empty one, aborts before anything is sent.
# Sending needs BOTH ODYSSEAN_WEEKLY_SEND=true and ODYSSEAN_EMAIL_DRY_RUN=false.
# WESTWATCH_MIGRATE=false skips `db migrate` (take a DB snapshot, then run it by hand).
set -eu

mode="${WESTWATCH_MODE:-shadow}"
send="${ODYSSEAN_WEEKLY_SEND:-false}"
recipients="${ODYSSEAN_EMAIL_RECIPIENTS:-}"

if [ "$send" = "true" ] && [ "$mode" = "shadow" ]; then
    case "$recipients" in
        "" | *,*)
            echo "westwatch: shadow mode needs exactly one recipient in ODYSSEAN_EMAIL_RECIPIENTS (the maintainer); refusing to send." >&2
            exit 1
            ;;
    esac
fi
if [ "$send" = "true" ] && [ "${ODYSSEAN_EMAIL_DRY_RUN:-true}" != "false" ]; then
    echo "westwatch: ODYSSEAN_WEEKLY_SEND=true also needs ODYSSEAN_EMAIL_DRY_RUN=false; refusing to send." >&2
    exit 1
fi

echo "westwatch: mode=${mode} send=${send}"
if [ "${WESTWATCH_MIGRATE:-true}" = "true" ]; then
    odyssean db migrate
fi
# A fresh DB has no employers, so every ATS connector fetches nothing. Idempotent: a re-run
# reports duplicates and exits 0; a real failure aborts under `set -e`.
odyssean employers seed

if [ "$send" = "true" ]; then
    exec odyssean run --weekly --fail-on-source-failure --confirm "$@"
fi
exec odyssean run --weekly --fail-on-source-failure "$@"
