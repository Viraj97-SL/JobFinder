"""
JobForge AI — Dispatcher Agent.

Deterministic agent (not Deep): no LLM reasoning needed.
Builds the Excel digest, packages tailored CVs, and sends the email.
"""

from __future__ import annotations

import smtplib
from datetime import date
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any

import pandas as pd
import structlog
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from jobforge.agents.base import BaseAgent
from jobforge.config.settings import OUTPUT_DIR, settings
from jobforge.models.cv import TailoredCV
from jobforge.models.job import ScoredJob
from jobforge.models.report import MarketReport
from jobforge.models.scoring import MatchSummary
from jobforge.models.state import JobForgeState

logger = structlog.get_logger(__name__)

_FORMULA_PREFIX_CHARS = ("=", "+", "-", "@")


def _excel_safe(value: str) -> str:
    """
    Neutralise CSV/formula injection: some connectors (e.g. the HN "Who is
    hiring" thread) surface fully anonymous, attacker-writable free text into
    title/company/skill fields. Excel/LibreOffice may interpret a cell
    starting with =, +, -, or @ as a formula when the digest is opened.
    """
    if value and value[0] in _FORMULA_PREFIX_CHARS:
        return f"'{value}"
    return value


class DispatcherAgent(BaseAgent):
    """Packages the daily digest Excel + tailored CVs and sends via email."""

    name = "dispatcher"

    async def run(self, state: JobForgeState) -> dict[str, Any]:
        """Build Excel, send email, return state update."""
        qualified = state.get("qualified_jobs", [])
        tailored_cvs = state.get("tailored_cvs", [])
        match_summary = state.get("match_summary", MatchSummary())

        # Create today's output directory
        today = date.today().isoformat()
        output_dir = OUTPUT_DIR / today
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "cvs").mkdir(exist_ok=True)

        # Build Excel digest
        excel_path = output_dir / "JobForge_Digest.xlsx"
        self._build_excel(qualified, tailored_cvs, excel_path)

        # Market intelligence: report + archive + carousel slides. Best-effort —
        # a failure here must never block the core job digest email.
        market_report, report_json_path, carousel_paths = self._build_market_intelligence(output_dir)

        # Send email — attach PDF if compiled, otherwise fall back to .tex
        def _best_cv_path(cv: TailoredCV) -> Path | None:
            pdf = Path(cv.pdf_path)
            if pdf.exists():
                return pdf
            tex = pdf.with_suffix(".tex")
            return tex if tex.exists() else None

        cv_paths = [p for cv in tailored_cvs if (p := _best_cv_path(cv)) is not None]

        email_sent = False
        try:
            email_sent = self._send_email(
                excel_path=excel_path,
                cv_paths=cv_paths,
                summary=match_summary,
                date_str=today,
                market_report=market_report,
                report_json_path=report_json_path,
                carousel_paths=carousel_paths,
            )
        except Exception as e:
            logger.error("dispatcher.email.failed", error=str(e))

        return {
            "excel_path": str(excel_path),
            "email_sent": email_sent,
            "market_report_path": str(report_json_path) if report_json_path else None,
        }

    def _build_market_intelligence(
        self, output_dir: Path
    ) -> tuple[MarketReport | None, Path | None, list[Path]]:
        """
        Build this week's MarketReport, archive it (append-only, so past
        figures stay reconstructable), and render carousel slides. Any
        failure here is logged and swallowed — market intelligence is a
        secondary product riding on the same data, not the pipeline's core
        job.
        """
        try:
            from jobforge.analytics.market_analyzer import MarketAnalyzer
            from jobforge.memory.dedup_store import ReportArchive
            from jobforge.reporting.carousel import generate_slides

            report = MarketAnalyzer().build_market_report()
            ReportArchive().archive(report)

            report_json_path = output_dir / "MarketReport.json"
            report_json_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

            carousel_dir = output_dir / "carousel"
            slide_results = generate_slides(report, carousel_dir)
            carousel_paths = [carousel_dir / r.filename for r in slide_results if r.saved]

            failed = [r.filename for r in slide_results if not r.saved]
            if failed:
                logger.warning("dispatcher.carousel.slides_failed", failed=failed)

            logger.info(
                "dispatcher.market_intelligence.built",
                report_path=str(report_json_path),
                slides_saved=len(carousel_paths),
            )
            return report, report_json_path, carousel_paths
        except Exception as e:
            logger.error("dispatcher.market_intelligence.failed", error=str(e))
            return None, None, []

    def _build_excel(
        self,
        qualified: list[ScoredJob],
        tailored_cvs: list[TailoredCV],
        output_path: Path,
    ) -> None:
        """Build a professionally formatted Excel digest."""
        cv_map = {cv.job_id: cv for cv in tailored_cvs}

        rows = []
        for rank, job in enumerate(qualified, 1):
            cv = cv_map.get(job.job.job_id)
            rows.append({
                "Rank": rank,
                "Match %": round(job.overall_score, 1),
                "Job Title": _excel_safe(job.job.title),
                "Company": _excel_safe(f"{job.job.company} [{job.job.company_stage}]" if job.job.company_stage and job.job.company_stage != "unknown" else job.job.company),
                "Location": _excel_safe(f"{job.job.location}, {job.job.work_model or ''}".strip(", ")),
                "Salary": job.job.salary_display,
                "Key Match Reasons": _excel_safe(", ".join(job.key_matching_skills[:3])),
                "Gaps": _excel_safe(", ".join(job.key_gaps[:3]) if job.key_gaps else "None identified"),
                "CV Variant": cv.variant_used if cv else "—",
                "Visa": job.visa_tag,
                "Startup": "Yes" if job.job.is_startup else "",
                "Sponsorship": "Yes" if job.job.offers_sponsorship else ("No" if job.job.citizens_only else "Unknown"),
                "Source": job.job.source,
                "Apply URL": job.job.url,
            })

        df = pd.DataFrame(rows)
        df.to_excel(str(output_path), index=False, sheet_name="Job Digest")

        # Apply formatting
        self._format_excel(output_path, len(rows))

        logger.info("dispatcher.excel.created", path=str(output_path), rows=len(rows))

    def _format_excel(self, path: Path, row_count: int) -> None:
        """Apply conditional formatting to the Excel digest."""
        from openpyxl import load_workbook

        wb = load_workbook(str(path))
        ws = wb.active

        # Header formatting
        header_fill = PatternFill("solid", fgColor="1B2A4A")
        header_font = Font(bold=True, color="FFFFFF", name="Arial", size=10)
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        # Data formatting
        green_fill = PatternFill("solid", fgColor="E8F5E9")
        amber_fill = PatternFill("solid", fgColor="FFF8E1")

        for row in ws.iter_rows(min_row=2, max_row=row_count + 1):
            score_cell = row[1]  # Match % column
            try:
                score = float(score_cell.value)
                if score >= 85:
                    score_cell.fill = green_fill
                elif score >= 70:
                    score_cell.fill = amber_fill
            except (ValueError, TypeError):
                pass

            for cell in row:
                cell.font = Font(name="Arial", size=9)
                cell.alignment = Alignment(vertical="center", wrap_text=True)

        # Column widths
        widths = [6, 8, 30, 22, 18, 16, 30, 25, 12, 14, 8, 12, 12, 40]
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w

        # Freeze header row
        ws.freeze_panes = "A2"

        wb.save(str(path))

    def _send_email(
        self,
        excel_path: Path,
        cv_paths: list[Path],
        summary: MatchSummary,
        date_str: str,
        market_report: MarketReport | None = None,
        report_json_path: Path | None = None,
        carousel_paths: list[Path] | None = None,
    ) -> bool:
        """Send the daily digest email with attachments."""
        cfg = settings.email
        if not cfg.user or not cfg.password:
            logger.warning("dispatcher.email.no_credentials")
            return False

        carousel_paths = carousel_paths or []

        # Build subject
        top_company = summary.highest_score_company or "N/A"
        subject = (
            f"JobForge AI | {date_str} | "
            f"{summary.total_qualified} Qualified Jobs | "
            f"Top: {summary.highest_score:.0f}% at {top_company}"
        )

        # Market intelligence section — rendered from the same MarketReport
        # that was archived and turned into carousel slides, so the email
        # never re-derives its own figures separately (see reporting/
        # email_summary.py docstring for why that matters).
        market_section = ""
        if market_report is not None:
            try:
                from jobforge.reporting.email_summary import build_market_highlights
                market_section = "\n\n" + build_market_highlights(market_report)
            except Exception as e:
                logger.warning("dispatcher.market_highlights.failed", error=str(e))

        # Build body
        body = f"""JobForge AI Daily Digest — {date_str}
{'='*50}

Pipeline Summary:
  Total scraped:    {summary.total_scraped}
  After dedup:      {summary.total_after_dedup}
  LLM scored:       {summary.total_scored}
  Qualified (>={settings.pipeline.match_threshold}%): {summary.total_qualified}
  Sponsoring roles: {summary.sponsoring_jobs_count}
  Startup roles:    {summary.startup_jobs_count}

Score Distribution:
  90-100%: {summary.score_distribution.get('90-100', 0)}
  80-89%:  {summary.score_distribution.get('80-89', 0)}
  70-79%:  {summary.score_distribution.get('70-79', 0)}

Top Match: {summary.highest_score:.0f}% at {top_company}

Attached: Excel digest + {len(cv_paths)} tailored CVs{f" + market report + {len(carousel_paths)} carousel slides" if report_json_path else ""}.
{market_section}
— JobForge AI (Autonomous Pipeline)
"""

        msg = MIMEMultipart()
        msg["From"] = cfg.user
        msg["To"] = cfg.recipient_email or cfg.user
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        # Attach Excel
        if excel_path.exists():
            with open(excel_path, "rb") as f:
                att = MIMEApplication(f.read(), Name=excel_path.name)
                att["Content-Disposition"] = f'attachment; filename="{excel_path.name}"'
                msg.attach(att)

        # Attach CVs (limit to top 10 to avoid email size issues)
        for cv_path in cv_paths[:10]:
            if cv_path.exists():
                with open(cv_path, "rb") as f:
                    att = MIMEApplication(f.read(), Name=cv_path.name)
                    att["Content-Disposition"] = f'attachment; filename="{cv_path.name}"'
                    msg.attach(att)

        # Attach the MarketReport JSON (single source of truth for this
        # week's figures) and whichever carousel slides passed validation.
        if report_json_path is not None and report_json_path.exists():
            with open(report_json_path, "rb") as f:
                att = MIMEApplication(f.read(), Name=report_json_path.name)
                att["Content-Disposition"] = f'attachment; filename="{report_json_path.name}"'
                msg.attach(att)

        for slide_path in carousel_paths:
            if slide_path.exists():
                with open(slide_path, "rb") as f:
                    att = MIMEApplication(f.read(), Name=slide_path.name)
                    att["Content-Disposition"] = f'attachment; filename="{slide_path.name}"'
                    msg.attach(att)

        # Send
        with smtplib.SMTP(cfg.host, cfg.port) as server:
            server.starttls()
            server.login(cfg.user, cfg.password)
            server.send_message(msg)

        logger.info("dispatcher.email.sent", to=cfg.recipient_email or cfg.user)
        return True
