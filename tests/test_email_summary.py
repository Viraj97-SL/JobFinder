"""
JobForge AI — Market Intelligence Email Highlights Tests.

The weekly digest email previously only ever showed flat metrics
(top skills, salary avg, sponsorship rate) via MarketAnalyzer.generate_text_
report(), never the newer analytics (WoW deltas, trend classification,
segmentation, sponsor register cross-check, divergence guard). These tests
cover the replacement renderer that surfaces all of it from the single
canonical MarketReport.
"""

from __future__ import annotations

from datetime import datetime

from jobforge.models.report import (
    MarketReport,
    MetricDelta,
    ReportMetadata,
    SalaryDivergence,
    SalaryPercentiles,
)
from jobforge.reporting.email_summary import build_market_highlights


def _empty_report(**overrides) -> MarketReport:
    metadata = ReportMetadata(
        generated_at=datetime(2026, 7, 15, 8, 0, 0), window_days=90, total_jobs=0,
    )
    defaults = dict(metadata=metadata)
    defaults.update(overrides)
    return MarketReport(**defaults)


class TestBuildMarketHighlights:
    def test_handles_empty_report_without_raising(self):
        text = build_market_highlights(_empty_report())

        assert "MARKET INTELLIGENCE" in text
        assert "insufficient" in text.lower() or "n/a" in text.lower()

    def test_includes_week_over_week_deltas(self):
        report = _empty_report(
            deltas={
                "total_volume": MetricDelta(
                    metric="total_volume", weeks=1, current=120, previous=100,
                    abs_change=20, pct_change=0.20, direction="up",
                ),
            }
        )
        text = build_market_highlights(report)

        assert "Total postings" in text
        assert "+20.0%" in text

    def test_flags_salary_divergence(self):
        report = _empty_report(
            salary_divergence=SalaryDivergence(
                diverges=True, weekly_median=46000, rolling_median=73000, pct_diff=0.37,
            ),
        )
        text = build_market_highlights(report)

        assert "DIVERGENCE FLAGGED" in text
        assert "46,000" in text
        assert "73,000" in text

    def test_does_not_flag_divergence_when_absent(self):
        report = _empty_report(
            salary_divergence=SalaryDivergence(diverges=False),
        )
        text = build_market_highlights(report)

        assert "DIVERGENCE FLAGGED" not in text

    def test_suppressed_salary_percentiles_render_as_insufficient_not_a_number(self):
        report = _empty_report(
            salary_percentiles=SalaryPercentiles(n=2, p25=None, p50=None, p75=None),
        )
        text = build_market_highlights(report)

        assert "Insufficient disclosed-salary data (n=2)" in text

    def test_reports_stated_vs_verified_sponsorship_separately(self):
        report = _empty_report(
            sponsorship={"total": 100, "sponsoring": 10, "sponsoring_pct": 10.0},
            sponsor_register={"total": 100, "licensed_sponsor": 25, "licensed_sponsor_pct": 25.0},
        )
        text = build_market_highlights(report)

        assert "JD-stated sponsorship" in text
        assert "Verified sponsor licence" in text
        assert "10 of 100" in text
        assert "25 of 100" in text

    def test_rising_and_cooling_skills_included(self):
        report = _empty_report(
            rising_cooling_skills={"rising": ["LangGraph", "RAG"], "cooling": ["Hadoop"]},
        )
        text = build_market_highlights(report)

        assert "LangGraph" in text
        assert "Hadoop" in text

    def test_top_role_categories_ranked_by_count(self):
        report = _empty_report(
            role_category_distribution={"Data Scientist": 5, "AI Engineer": 20, "MLOps": 10},
        )
        text = build_market_highlights(report)

        ai_pos = text.index("AI Engineer")
        mlops_pos = text.index("MLOps")
        ds_pos = text.index("Data Scientist")
        assert ai_pos < mlops_pos < ds_pos
