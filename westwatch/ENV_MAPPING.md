# Environment variable mapping: existing Railway variables to Westwatch (Odyssean)

Nothing needs re-configuring in Railway. `weekly.sh` maps each existing variable to its `ODYSSEAN_*`
name when that name is unset (an explicit `ODYSSEAN_*` value always wins). Values are never printed.

| Existing variable | Resolved to | Notes |
|---|---|---|
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | `ODYSSEAN_SOURCES_ADZUNA_APP_ID`, `_APP_KEY` | A present key enables the source. |
| `REED_API_KEY` | `ODYSSEAN_SOURCES_REED_API_KEY` | Same. |
| `RESEND_API_KEY` | `ODYSSEAN_EMAIL_RESEND_API_KEY`, transport `resend` | Preferred when present. |
| `SMTP_USER`, `SMTP_PASSWORD` | `ODYSSEAN_EMAIL_SMTP_USERNAME`, `_PASSWORD`, transport `smtp` | Defaults `smtp.gmail.com`, 587, `starttls`. Used only when no Resend key. |
| `EMAIL_FROM` | `ODYSSEAN_EMAIL_SENDER` | Falls back to `SMTP_USER` for SMTP. |
| `RECIPIENT_EMAIL` | `ODYSSEAN_EMAIL_RECIPIENTS` | Comma-separated list is fine. |
| `DATABASE_URL` | `ODYSSEAN_DATABASE_URL` | `postgres://` and `postgresql://` are both accepted (odyssean maps them to pg8000). |
| `GEMINI_API_KEY` | `ODYSSEAN_LLM_API_KEY`, provider `gemini`, model `gemini-2.5-flash` | Only if the `google-genai` SDK is installed; the default image does not include it, so the LLM stays off (zero calls) with a log note. |
| `TAVILY_API_KEY` | not used | |

Behaviour: sends for real by default. `ODYSSEAN_WEEKLY_SEND=false` prepares the email without sending.
Optional: `ODYSSEAN_SPEC` (build), `ODYSSEAN_SNAPSHOT_USE=noncommercial` (publication gate; unset fails
closed and excludes non-commercial sources, which may trigger the low-sample refusal, exit 3),
`WESTWATCH_MIGRATE=false`.

Check the mapping without any network or send: `WESTWATCH_MAP_ONLY=true sh weekly.sh` prints the
resolved `ODYSSEAN_*` variable names.
