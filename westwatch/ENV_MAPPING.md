# Environment variable mapping: old JobForge service to Westwatch (Odyssean)

The old service's variables are listed in the root `railway.toml`. Westwatch is a second service
in the same Railway project, so keys can be reused by reference instead of copying values
(`${{shared.NAME}}` for project shared variables, `${{OldServiceName.NAME}}` for another service's
variable). A reference keeps one source of truth; do not paste secret values into this repo.

| Old variable | Westwatch variable | Reuse by reference? | Notes |
|---|---|---|---|
| `ADZUNA_APP_ID` | `ODYSSEAN_SOURCES_ADZUNA_APP_ID` | Yes: `${{OldService.ADZUNA_APP_ID}}` | Optional; unset means the source is skipped. |
| `ADZUNA_APP_KEY` | `ODYSSEAN_SOURCES_ADZUNA_APP_KEY` | Yes | Same. |
| `REED_API_KEY` | `ODYSSEAN_SOURCES_REED_API_KEY` | Yes | Same. Check the key's terms allow this use before enabling. |
| `RESEND_API_KEY` | `ODYSSEAN_EMAIL_RESEND_API_KEY` | Yes | Also set `ODYSSEAN_EMAIL_TRANSPORT=resend`. |
| `SMTP_USER` | `ODYSSEAN_EMAIL_SMTP_USERNAME` | Yes | Alternative to Resend; set `ODYSSEAN_EMAIL_TRANSPORT=smtp`. |
| `SMTP_PASSWORD` | `ODYSSEAN_EMAIL_SMTP_PASSWORD` | Yes | Same. |
| (none; Gmail implied) | `ODYSSEAN_EMAIL_SMTP_HOST`, `_SMTP_PORT`, `_SMTP_SECURITY` | No | New; e.g. `smtp.gmail.com`, `587`, `starttls`. |
| `EMAIL_FROM` | `ODYSSEAN_EMAIL_SENDER` | Yes | Must be an address the transport may send from. |
| `RECIPIENT_EMAIL` | `ODYSSEAN_EMAIL_RECIPIENTS` | **No: set the maintainer's address directly** | Shadow mode: exactly one address. `weekly.sh` refuses to send otherwise. Do not reference the old value, which may list readers. |
| `DATABASE_URL` | `ODYSSEAN_DATABASE_URL` | **No, never** | Must point at Westwatch's OWN new Postgres: `${{NewPostgres.DATABASE_URL}}`. Railway gives `postgresql://` URLs; Odyssean uses it with the `postgres` extra (check that the driver prefix is accepted on the first dry run). |
| `GEMINI_API_KEY` | not needed | n/a | `ODYSSEAN_LLM_PROVIDER` defaults to `none`: zero LLM calls. Leave it unset. |
| `TAVILY_API_KEY` | not needed | n/a | Odyssean has no Tavily use. |

New variables with no old equivalent: `ODYSSEAN_SPEC` (build arg), `WESTWATCH_MODE=shadow`,
`ODYSSEAN_WEEKLY_SEND`, `ODYSSEAN_EMAIL_DRY_RUN`, `ODYSSEAN_SNAPSHOT_USE`, optional
`WESTWATCH_MIGRATE`. See the comments in `railway.toml`.
