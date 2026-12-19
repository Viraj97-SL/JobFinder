"""Westwatch send guard: one email per ISO week, even when Railway runs the job twice.

Railway starts this cron service on every deploy, as well as on its schedule, and odyssean
itself does not remember which weeks it has emailed. This helper records each sent week in the
odyssean database, in its own `westwatch` schema (odyssean's migrations never touch it), so a
deploy-triggered run re-runs the pipeline and builds the snapshot but does not email again.

    python sent_guard.py week          print the week `odyssean run --weekly` reports
    python sent_guard.py check WEEK    exit 0 if WEEK was already sent, 1 if not
    python sent_guard.py mark WEEK     record WEEK as sent (idempotent)

Any error exits 3, never 1, so a database fault can not read as "not sent yet".
"""

from __future__ import annotations

import re
import sys

from sqlalchemy import Engine, text

WEEK_PATTERN = re.compile(r"^\d{4}-W\d{2}$")
EXIT_SENT, EXIT_NOT_SENT, EXIT_USAGE, EXIT_ERROR = 0, 1, 2, 3
DDL = (
    "CREATE SCHEMA IF NOT EXISTS westwatch",
    "CREATE TABLE IF NOT EXISTS westwatch.sent_week ("
    " week varchar(8) PRIMARY KEY,"
    " sent_at timestamptz NOT NULL DEFAULT now())",
)


def _engine() -> Engine:
    from odyssean.config.settings import load_settings
    from odyssean.storage.engine import create_db_engine

    return create_db_engine(load_settings())


def _ensure_table(engine: Engine) -> None:
    with engine.begin() as conn:
        for statement in DDL:
            conn.execute(text(statement))


def report_week() -> str:
    from odyssean.cli import wiring
    from odyssean.cli.weekly import default_week

    return default_week(wiring.today())


def is_sent(engine: Engine, week: str) -> bool:
    _ensure_table(engine)
    with engine.connect() as conn:
        found = conn.execute(
            text("SELECT 1 FROM westwatch.sent_week WHERE week = :week"), {"week": week}
        ).first()
    return found is not None


def mark_sent(engine: Engine, week: str) -> None:
    _ensure_table(engine)
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO westwatch.sent_week (week) VALUES (:week) ON CONFLICT DO NOTHING"),
            {"week": week},
        )


def main(argv: list[str]) -> int:
    if argv == ["week"]:
        print(report_week())
        return 0
    if len(argv) != 2 or argv[0] not in {"check", "mark"} or not WEEK_PATTERN.match(argv[1]):
        print(__doc__, file=sys.stderr)
        return EXIT_USAGE
    command, week = argv
    engine = _engine()
    try:
        if command == "check":
            return EXIT_SENT if is_sent(engine, week) else EXIT_NOT_SENT
        mark_sent(engine, week)
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as exc:  # fail closed: the caller must not send on an unknown state
        print(f"westwatch send guard: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(EXIT_ERROR)
