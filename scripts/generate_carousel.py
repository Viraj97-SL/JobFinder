"""
JobForge AI — LinkedIn Carousel Generator CLI.

Reads a MarketReport JSON (produced by `scripts/market_report.py --json`) and
renders 5 slide PNGs for the weekly LinkedIn carousel. Every slide is passed
through the Phase 4.3 render-validation gate (jobforge.analytics.validation:
check_no_nan_or_inf, check_card_not_empty, check_no_overlapping_text) before
it's written to disk. A slide that fails validation is never shipped
silently — the run prints which slide(s) need manual review and exits
non-zero, mirroring the same "flag, don't silently pick" philosophy as the
salary-divergence guard. Slides that DO pass are still written even if a
sibling slide fails.

The actual slide-building and validation-gate logic lives in
jobforge.reporting.carousel (installed package, not scripts/) so it can also
be imported directly by the Dispatcher agent to attach slides to the weekly
digest email — this script is just the standalone CLI entry point.

Usage:
    python scripts/market_report.py --json > outputs/market_report.json
    python scripts/generate_carousel.py outputs/market_report.json --outdir outputs/carousel/
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from jobforge.models.report import MarketReport  # noqa: E402
from jobforge.reporting.carousel import SlideResult, generate_slides  # noqa: E402

__all__ = ["SlideResult", "generate_slides"]


def main() -> int:
    parser = argparse.ArgumentParser(description="JobForge AI — LinkedIn Carousel Generator")
    parser.add_argument("report_path", type=Path, help="Path to a MarketReport JSON file")
    parser.add_argument(
        "--outdir", type=Path, default=Path("outputs/carousel"),
        help="Output directory for slide PNGs (default: outputs/carousel/)",
    )
    args = parser.parse_args()

    report = MarketReport.model_validate_json(args.report_path.read_text(encoding="utf-8"))
    results = generate_slides(report, args.outdir)

    failed = [result for result in results if not result.saved]
    for result in results:
        status = "OK" if result.saved else "FAILED"
        print(f"  [{status}] {result.filename}")
        for reason in result.reasons:
            print(f"      - {reason}")

    if failed:
        print("\nNEEDS MANUAL REVIEW: one or more slides failed the render-validation gate.")
        print(f"  {len(failed)}/{len(results)} slide(s) failed — not written to {args.outdir}")
        return 1

    print(f"\nAll {len(results)} slides passed validation and were written to {args.outdir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
