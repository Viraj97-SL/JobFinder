#!/bin/sh
# Westwatch weekly entry point (adapted from odyssean's docker/weekly.sh). This is the production job.
# Maps the legacy Railway variable names onto ODYSSEAN_* (only where the ODYSSEAN_ one is unset),
# migrates, seeds employers, runs the pipeline, builds the snapshot and sends the email.
# Exit codes are those of `odyssean run --weekly`: 0 ok, 1 hard failure, 2 usage, 3 policy refusal.
#
# Sends by default. ODYSSEAN_WEEKLY_SEND=false prepares the email without sending (dry run).
# WESTWATCH_MIGRATE=false skips `db migrate` (take a DB snapshot, then run it by hand).
# WESTWATCH_MAP_ONLY=true stops after the variable mapping and prints the resolved ODYSSEAN_ names.
set -eu

# default_var NAME VALUE: export NAME=VALUE only when NAME is unset or empty and VALUE is non-empty.
default_var() {
    eval "current=\${$1:-}"
    if [ -z "$current" ] && [ -n "$2" ]; then
        export "$1=$2"
    fi
}

# Sources: a present key enables the source (odyssean skips a source whose key is unset).
default_var ODYSSEAN_SOURCES_ADZUNA_APP_ID "${ADZUNA_APP_ID:-}"
default_var ODYSSEAN_SOURCES_ADZUNA_APP_KEY "${ADZUNA_APP_KEY:-}"
default_var ODYSSEAN_SOURCES_REED_API_KEY "${REED_API_KEY:-}"

# The snapshot is a non-commercial publication (maintainer's decision), so non-commercial sources
# (Adzuna, Reed) are eligible. Set ODYSSEAN_SNAPSHOT_USE yourself to override.
default_var ODYSSEAN_SNAPSHOT_USE noncommercial

# Database: odyssean maps plain postgres:// and postgresql:// onto its pg8000 driver itself.
default_var ODYSSEAN_DATABASE_URL "${DATABASE_URL:-}"

# Email: Resend when its key is present, otherwise SMTP (Gmail defaults) from SMTP_USER/SMTP_PASSWORD.
default_var ODYSSEAN_EMAIL_SENDER "${EMAIL_FROM:-}"
default_var ODYSSEAN_EMAIL_RECIPIENTS "${RECIPIENT_EMAIL:-}"
if [ -n "${RESEND_API_KEY:-}" ] || [ -n "${ODYSSEAN_EMAIL_RESEND_API_KEY:-}" ]; then
    default_var ODYSSEAN_EMAIL_RESEND_API_KEY "${RESEND_API_KEY:-}"
    default_var ODYSSEAN_EMAIL_TRANSPORT resend
elif [ -n "${SMTP_USER:-}" ] || [ -n "${ODYSSEAN_EMAIL_SMTP_USERNAME:-}" ]; then
    default_var ODYSSEAN_EMAIL_TRANSPORT smtp
    default_var ODYSSEAN_EMAIL_SMTP_HOST smtp.gmail.com
    default_var ODYSSEAN_EMAIL_SMTP_PORT 587
    default_var ODYSSEAN_EMAIL_SMTP_SECURITY starttls
    default_var ODYSSEAN_EMAIL_SMTP_USERNAME "${SMTP_USER:-}"
    default_var ODYSSEAN_EMAIL_SMTP_PASSWORD "${SMTP_PASSWORD:-}"
    # Gmail rejects a From that is not the account, so fall back to the SMTP user.
    default_var ODYSSEAN_EMAIL_SENDER "${SMTP_USER:-}"
fi

# LLM: Gemini only when the SDK is installed (the extra `llm-gemini` is not in the default image).
if [ -n "${GEMINI_API_KEY:-}" ] && [ -z "${ODYSSEAN_LLM_PROVIDER:-}" ]; then
    if python -c "import google.genai" >/dev/null 2>&1; then
        default_var ODYSSEAN_LLM_API_KEY "${GEMINI_API_KEY}"
        export ODYSSEAN_LLM_PROVIDER=gemini
        default_var ODYSSEAN_LLM_MODEL gemini-2.5-flash
    else
        echo "westwatch: GEMINI_API_KEY set but google-genai is not installed; LLM stays off." >&2
    fi
fi

send="${ODYSSEAN_WEEKLY_SEND:-true}"
if [ "$send" = "true" ]; then
    default_var ODYSSEAN_EMAIL_DRY_RUN false
else
    default_var ODYSSEAN_EMAIL_DRY_RUN true
fi

if [ "${WESTWATCH_MAP_ONLY:-false}" = "true" ]; then
    # Names only, never values.
    env | sed -n 's/^\(ODYSSEAN_[A-Z0-9_]*\)=.*/\1/p' | sort
    exit 0
fi

if [ "$send" = "true" ]; then
    if [ -z "${ODYSSEAN_EMAIL_RECIPIENTS:-}" ]; then
        echo "westwatch: no recipients (set RECIPIENT_EMAIL or ODYSSEAN_EMAIL_RECIPIENTS); refusing to send." >&2
        exit 1
    fi
    if [ "${ODYSSEAN_EMAIL_DRY_RUN:-true}" != "false" ]; then
        echo "westwatch: sending needs ODYSSEAN_EMAIL_DRY_RUN=false; refusing to send." >&2
        exit 1
    fi
fi

echo "westwatch: send=${send}"
if [ "${WESTWATCH_MIGRATE:-true}" = "true" ]; then
    odyssean db migrate
fi
# A fresh DB has no employers, so every ATS connector fetches nothing. Idempotent: a re-run
# reports duplicates and exits 0; a real failure aborts under `set -e`.
odyssean employers seed

# Railway starts this job on every deploy as well as on schedule, so a week that was already
# emailed is run again as a dry run (pipeline and snapshot, no email). The guard records sent
# weeks in the database (schema `westwatch`); see westwatch/sent_guard.py.
guard="python /usr/local/lib/westwatch/sent_guard.py"
if [ "$send" = "true" ]; then
    week="$($guard week)"
    set +e
    $guard check "$week"
    sent=$?
    set -e
    if [ "$sent" -eq 0 ]; then
        echo "westwatch: ${week} was already emailed; running without sending."
        exec odyssean run --weekly --fail-on-source-failure "$@"
    elif [ "$sent" -ne 1 ]; then
        echo "westwatch: the send guard failed (exit ${sent}); refusing to send." >&2
        exit 1
    fi
    set +e
    odyssean run --weekly --fail-on-source-failure --confirm "$@"
    rc=$?
    set -e
    if [ "$rc" -eq 0 ]; then
        $guard mark "$week"
        echo "westwatch: recorded ${week} as emailed."
    fi
    exit "$rc"
fi
exec odyssean run --weekly --fail-on-source-failure "$@"
