"""
Shared data loaders and palette for the workshop viz scripts.

Every viz/*.py chart script loads through here so all five charts (+ the
dashboard) read the same tables the same way and share one visual language.
Not a standalone script — imported by the others, which each still run with
`python viz/0N_*.py` on their own (the script's own directory is on
sys.path automatically).

Data comes from data/exports/ (produced by scripts/export_for_viz.py against
the `market` schema — run that first). This schema is a separate,
general-purpose market-intelligence agent's database, not JobForge's own —
there is no CV-match score anywhere in it, so "tier" here means a salary
tercile band, not a score bucket. See viz/README.md for every caveat.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

# Make src importable when these scripts are run directly (mirrors
# scripts/market_report.py's pattern) — used only for the one pure,
# dependency-free week_start helper below.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from jobforge.analytics.trends import classify_rising_cooling, week_start  # noqa: E402 (see sys.path.insert above)
from jobforge.utils.geography import normalize_location  # noqa: E402 (same import, also pure/dependency-free)

ROOT_DIR = Path(__file__).resolve().parent.parent
EXPORT_DIR = ROOT_DIR / "data" / "exports"
OUTPUT_DIR = Path(__file__).resolve().parent / "output"

# ── Palette (validated instance from the dataviz skill's references/palette.md) ──
# Fixed categorical order — assign by entity identity, never by rank/value.
CATEGORICAL = [
    ("blue", "#2a78d6"),
    ("green", "#008300"),
    ("magenta", "#e87ba4"),
    ("yellow", "#eda100"),
    ("aqua", "#1baf7a"),
    ("orange", "#eb6834"),
    ("violet", "#4a3aa7"),
    ("red", "#e34948"),
]
CATEGORICAL_HEXES = [hex_ for _, hex_ in CATEGORICAL]

# Sequential blue ramp (light -> dark), used for ordinal/magnitude encodings.
SEQUENTIAL_BLUE = {
    100: "#cde2fb", 150: "#b7d3f6", 200: "#9ec5f4", 250: "#86b6ef",
    300: "#6da7ec", 350: "#5598e7", 400: "#3987e5", 450: "#2a78d6",
    500: "#256abf", 550: "#1c5cab", 600: "#184f95", 650: "#104281", 700: "#0d366b",
}

# Ordinal pay-band ramp — lower/mid/upper salary tercile as light->dark steps
# of one hue, mirroring how a genuine score tier would be encoded (this
# schema has no CV-match score to build tiers from — see module docstring).
PAY_BAND_ORDER = ["lower", "mid", "upper"]
PAY_BAND_COLORS = {
    "lower": SEQUENTIAL_BLUE[250],
    "mid": SEQUENTIAL_BLUE[450],
    "upper": SEQUENTIAL_BLUE[650],
}

STATUS_GOOD = "#0ca30c"
STATUS_CRITICAL = "#d03b3b"

SURFACE = "#fcfcfb"
PAGE_PLANE = "#f9f9f7"
INK_PRIMARY = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRIDLINE = "#e1e0d9"
BASELINE = "#c3c2b7"
CARD_BORDER = "rgba(11,11,11,0.10)"
CARD_SHADOW = "0 1px 2px rgba(11,11,11,0.04), 0 8px 24px rgba(11,11,11,0.06)"

# Diverging pair (blue <-> red) for polarity encodings — e.g. a salary
# premium/discount vs. the market median. Neutral midpoint is gray, per
# the dataviz skill's documented pair (blue<->aqua was rejected there since
# both read as cool; blue<->red reads as opposite poles).
DIVERGING_POSITIVE = SEQUENTIAL_BLUE[450]
DIVERGING_NEGATIVE = "#e34948"
DIVERGING_NEUTRAL = "#c3c2b7"

# ── Typography — sized up from each library's default (10-12px reads as
# fine print once a chart is embedded at half the dashboard's width) ──
FONT_FAMILY = "system-ui, -apple-system, Segoe UI, sans-serif"
FONT_SIZE_TITLE = 17
FONT_SIZE_SUBTITLE = 12
FONT_SIZE_AXIS_TITLE = 13
FONT_SIZE_TICK = 12

_ACRONYMS = {"ai", "ml", "nlp", "llm"}
_WORD_OVERRIDES = {"mlops": "MLOps"}


def humanize_label(raw: str) -> str:
    """
    'ai_engineer' -> 'AI Engineer', 'data_scientist' -> 'Data Scientist'.

    Category values across this schema (role_category, work_model, pay
    bands) are snake_case in the DB — fine for code, unreadable as an axis
    label. Known ML/AI acronyms are upper-cased; everything else is
    title-cased word by word.
    """
    words = str(raw).replace("_", " ").split()
    out = []
    for w in words:
        lowered = w.lower()
        if lowered in _WORD_OVERRIDES:
            out.append(_WORD_OVERRIDES[lowered])
        elif lowered in _ACRONYMS:
            out.append(w.upper())
        else:
            out.append(w.capitalize())
    return " ".join(out)


PLOTLY_LAYOUT_KWARGS = dict(
    plot_bgcolor=SURFACE,
    paper_bgcolor=SURFACE,
    font=dict(family=FONT_FAMILY, color=INK_PRIMARY, size=FONT_SIZE_TICK),
    title_font=dict(size=FONT_SIZE_TITLE, color=INK_PRIMARY),
    margin=dict(l=60, r=30, t=70, b=50),
)


def style_plotly_axes(fig) -> None:
    """Apply the shared readability + palette styling to a plotly figure's axes."""
    fig.update_xaxes(
        gridcolor=GRIDLINE, linecolor=INK_SECONDARY, zeroline=False,
        title_font=dict(size=FONT_SIZE_AXIS_TITLE, color=INK_SECONDARY),
        tickfont=dict(size=FONT_SIZE_TICK, color=INK_SECONDARY),
    )
    fig.update_yaxes(
        gridcolor=GRIDLINE, linecolor=INK_SECONDARY, zeroline=False,
        title_font=dict(size=FONT_SIZE_AXIS_TITLE, color=INK_SECONDARY),
        tickfont=dict(size=FONT_SIZE_TICK, color=INK_SECONDARY),
    )


def style_mpl_axes(ax, hide_spines: tuple[str, ...] = ("top", "right", "left")) -> None:
    """Apply the shared readability + palette styling to a matplotlib Axes."""
    for spine in hide_spines:
        ax.spines[spine].set_visible(False)
    for spine in ("bottom", "left"):
        if spine not in hide_spines:
            ax.spines[spine].set_color(BASELINE)
    ax.tick_params(colors=INK_SECONDARY, labelsize=FONT_SIZE_TICK)
    ax.xaxis.label.set_color(INK_SECONDARY)
    ax.yaxis.label.set_color(INK_SECONDARY)
    ax.xaxis.label.set_fontsize(FONT_SIZE_AXIS_TITLE)
    ax.yaxis.label.set_fontsize(FONT_SIZE_AXIS_TITLE)


def with_valid_salary(jobs: pd.DataFrame) -> pd.DataFrame:
    """
    jobs rows with a real disclosed salary_midpoint.

    Excludes both nulls and exact 0 — 28 rows have salary_min=salary_max=0,
    a placeholder rather than a real disclosed figure (not a judgment call:
    £0 isn't a wage). A further ~140 rows sit under £1,000 and read as
    day-rate contract values misplaced in an annual-looking field (there is
    no salary-period column in this schema at all to disambiguate, unlike
    JobForge's partial one) — those are left in but every chart using this
    data calls that out directly, per viz/README.md.
    """
    return jobs[jobs["salary_midpoint"].notna() & (jobs["salary_midpoint"] > 0)]


def assign_pay_band(salary_midpoints: pd.Series) -> pd.Series:
    """Lower/mid/upper tercile of disclosed salary_midpoint (qcut, data-derived — no fixed thresholds exist here)."""
    return pd.qcut(salary_midpoints, q=3, labels=PAY_BAND_ORDER, duplicates="drop").astype(str)


def _require_export(path: Path) -> None:
    if not path.exists():
        sys.exit(
            f"Missing {path}.\n"
            "Run `python scripts/export_for_viz.py` first (Phase 1) to "
            "populate data/exports/."
        )


def load_jobs() -> pd.DataFrame:
    """The full jobs export — one row per posting (market schema)."""
    path = EXPORT_DIR / "jobmarket.parquet"
    _require_export(path)
    df = pd.read_parquet(path)
    df["scraped_at"] = pd.to_datetime(df["scraped_at"], errors="coerce", utc=True)
    return df


def load_job_skills() -> pd.DataFrame:
    """job_skills export — one row per (job, skill) tag."""
    path = EXPORT_DIR / "job_skills.csv"
    _require_export(path)
    df = pd.read_csv(path)
    df["extracted_at"] = pd.to_datetime(df["extracted_at"], errors="coerce", utc=True)
    return df


def load_seen_jobs() -> pd.DataFrame:
    path = EXPORT_DIR / "seen_jobs.csv"
    _require_export(path)
    df = pd.read_csv(path)
    df["first_seen"] = pd.to_datetime(df["first_seen"], errors="coerce", utc=True)
    df["last_seen"] = pd.to_datetime(df["last_seen"], errors="coerce", utc=True)
    return df


def load_skill_cooccurrence() -> pd.DataFrame:
    path = EXPORT_DIR / "skill_cooccurrence.csv"
    _require_export(path)
    df = pd.read_csv(path)
    df["week"] = pd.to_datetime(df["week"], errors="coerce")
    return df


def load_pipeline_runs() -> pd.DataFrame:
    path = EXPORT_DIR / "pipeline_runs.csv"
    _require_export(path)
    df = pd.read_csv(path)
    df["started_at"] = pd.to_datetime(df["started_at"], errors="coerce", utc=True)
    return df


def load_weekly_snapshots() -> pd.DataFrame:
    """Pre-computed weekly aggregates (salary percentiles, job_count, rates) — see viz/README.md for caveats."""
    path = EXPORT_DIR / "weekly_snapshots.csv"
    _require_export(path)
    df = pd.read_csv(path)
    df["week_start"] = pd.to_datetime(df["week_start"], errors="coerce")
    return df


def weekly_counts(timestamps: pd.Series, values: pd.Series | None = None) -> pd.Series:
    """Thin re-export of jobforge.analytics.trends.weekly_series for the viz scripts."""
    from jobforge.analytics.trends import weekly_series

    return weekly_series(timestamps, values)


def ensure_output_dir() -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR


def categorical_color_map(labels: list[str]) -> dict[str, str]:
    """
    Stable label -> hex mapping from the fixed categorical order.

    Sorted alphabetically once so a color always belongs to the same label
    run to run, rather than being reassigned by whatever order a groupby
    happens to produce. Past 8 distinct labels (the palette's slot count),
    the rest fold to muted ink rather than generating new hues.
    """
    ordered_labels = sorted(labels)
    color_map = {label: INK_MUTED for label in ordered_labels}
    for label, hex_ in zip(ordered_labels, CATEGORICAL_HEXES):
        color_map[label] = hex_
    return color_map


__all__ = [
    "CATEGORICAL", "CATEGORICAL_HEXES", "SEQUENTIAL_BLUE", "PAY_BAND_ORDER", "PAY_BAND_COLORS",
    "STATUS_GOOD", "STATUS_CRITICAL", "SURFACE", "PAGE_PLANE", "INK_PRIMARY", "INK_SECONDARY",
    "INK_MUTED", "GRIDLINE", "BASELINE", "CARD_BORDER", "CARD_SHADOW", "DIVERGING_POSITIVE",
    "DIVERGING_NEGATIVE", "DIVERGING_NEUTRAL", "FONT_FAMILY", "FONT_SIZE_TITLE",
    "FONT_SIZE_SUBTITLE", "FONT_SIZE_AXIS_TITLE", "FONT_SIZE_TICK", "PLOTLY_LAYOUT_KWARGS",
    "style_plotly_axes", "style_mpl_axes", "humanize_label", "assign_pay_band",
    "with_valid_salary", "load_jobs", "load_job_skills", "load_seen_jobs",
    "load_skill_cooccurrence", "load_pipeline_runs", "load_weekly_snapshots",
    "weekly_counts", "ensure_output_dir", "categorical_color_map",
    "week_start", "classify_rising_cooling", "normalize_location", "EXPORT_DIR", "OUTPUT_DIR",
]
