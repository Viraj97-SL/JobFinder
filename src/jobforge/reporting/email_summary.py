"""
JobForge AI — Market Intelligence Email Highlights.

Renders a concise "what changed this week" text block from the single
canonical MarketReport for the weekly digest email body. Deliberately reuses
the already-built MarketReport object (the same one archived and turned into
carousel slides) rather than re-querying MarketAnalyzer separately — having
two independent code paths derive the same figures is exactly how the
salary-median divergence (~£46k vs ~£73k) shipped inconsistently before.

Every figure rendered here already carries its own honesty guarantees from
MarketReport/MarketAnalyzer: percentile suppression below the minimum sample
size, and the salary divergence guard — this module only formats what's
already there, it never computes or estimates a number of its own.
"""

from __future__ import annotations

from jobforge.models.report import MarketReport

_DELTA_ORDER = ["total_volume", "sponsorship_rate", "startup_share", "salary_median"]
_DELTA_LABELS = {
    "total_volume": "Total postings",
    "sponsorship_rate": "Sponsorship rate",
    "startup_share": "Startup share",
    "salary_median": "Salary median",
}
_DIRECTION_ARROW = {"up": "^", "down": "v", "flat": "-", "unknown": "?"}


def _format_deltas(report: MarketReport) -> list[str]:
    lines = []
    for key in _DELTA_ORDER:
        delta = report.deltas.get(key)
        label = _DELTA_LABELS[key]
        if delta is None or delta.pct_change is None:
            lines.append(f"  {label:<18} n/a (insufficient history)")
            continue
        arrow = _DIRECTION_ARROW.get(delta.direction, "?")
        lines.append(f"  {label:<18} {arrow} {delta.pct_change:+.1%} vs last week")
    return lines


def _format_rising_cooling(report: MarketReport, top_n: int = 5) -> list[str]:
    rising = report.rising_cooling_skills.get("rising", [])[:top_n]
    cooling = report.rising_cooling_skills.get("cooling", [])[:top_n]
    lines = []
    if rising:
        lines.append(f"  Rising:  {', '.join(rising)}")
    if cooling:
        lines.append(f"  Cooling: {', '.join(cooling)}")
    if not rising and not cooling:
        lines.append("  Not enough trend history yet.")
    return lines


def _format_salary(report: MarketReport) -> list[str]:
    p = report.salary_percentiles
    lines = []
    if p.p50 is None:
        lines.append(f"  Insufficient disclosed-salary data (n={p.n})")
    else:
        lines.append(f"  P25 £{p.p25:,.0f}  ·  P50 £{p.p50:,.0f}  ·  P75 £{p.p75:,.0f}  (n={p.n})")

    if report.salary_divergence.diverges:
        weekly = report.salary_divergence.weekly_median
        rolling = report.salary_divergence.rolling_median
        pct = report.salary_divergence.pct_diff or 0.0
        lines.append(
            f"  DIVERGENCE FLAGGED: weekly snapshot £{weekly:,.0f} vs "
            f"90-day rolling £{rolling:,.0f} ({pct:.0%} apart) — treat weekly figure with caution"
        )
    return lines


def _format_sponsor_intelligence(report: MarketReport) -> list[str]:
    stated = report.sponsorship
    verified = report.sponsor_register
    lines = []
    if stated.get("total"):
        lines.append(f"  JD-stated sponsorship:   {stated['sponsoring']} of {stated['total']} roles ({stated.get('sponsoring_pct', 0)}%)")
    if verified.get("total"):
        lines.append(
            f"  Verified sponsor licence: {verified['licensed_sponsor']} of {verified['total']} roles "
            f"({verified.get('licensed_sponsor_pct', 0)}%) — cross-checked vs the Home Office register"
        )
    if not lines:
        lines.append("  No sponsorship data available this window.")
    return lines


def _format_top_role_categories(report: MarketReport, top_n: int = 3) -> list[str]:
    ranked = sorted(report.role_category_distribution.items(), key=lambda kv: -kv[1])[:top_n]
    if not ranked:
        return ["  No role-category data available."]
    return [f"  {category:<20} {count}" for category, count in ranked]


def build_market_highlights(report: MarketReport) -> str:
    """Render the weekly 'what's new' market intelligence block for the email body."""
    meta = report.metadata
    lines: list[str] = []
    sep = "-" * 50

    lines.append("MARKET INTELLIGENCE — WHAT CHANGED THIS WEEK")
    lines.append(f"({meta.window_days}-day window  |  {meta.total_jobs} jobs tracked  |  generated {meta.generated_at:%Y-%m-%d %H:%M} UTC)")
    lines.append(sep)

    lines.append("\nWeek-over-Week:")
    lines.extend(_format_deltas(report))

    lines.append("\nSkill Trends:")
    lines.extend(_format_rising_cooling(report))

    lines.append("\nSalary (annual, disclosed roles):")
    lines.extend(_format_salary(report))

    lines.append("\nVisa Sponsorship:")
    lines.extend(_format_sponsor_intelligence(report))

    lines.append("\nTop Role Categories:")
    lines.extend(_format_top_role_categories(report))

    if meta.divergence_flagged:
        lines.append("\n[!] This week's report has a flagged data-quality item above — see divergence note.")

    lines.append("\nFull MarketReport JSON + carousel slides attached.")

    return "\n".join(lines)
