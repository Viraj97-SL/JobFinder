"""
Candidate profile loader.

Personal context (education, work history, visa stance, commute location,
transferable-skills mapping) lives in a git-ignored file, never in code:

  data/candidate_profile.md          your real profile (git-ignored)
  data/candidate_profile.example.md  committed fictional fallback

The text is injected into the Matchmaker system prompt.
"""

from __future__ import annotations

from pathlib import Path

import structlog

logger = structlog.get_logger(__name__)

PROFILE_FILENAME = "candidate_profile.md"
EXAMPLE_PROFILE_FILENAME = "candidate_profile.example.md"
_DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data"


def load_candidate_profile(
    path: Path | str | None = None,
    example_path: Path | str | None = None,
) -> str:
    """Return the profile text, falling back to the fictional example with a warning."""
    profile_path = Path(path) if path else _DEFAULT_DATA_DIR / PROFILE_FILENAME
    default_example = profile_path.parent / EXAMPLE_PROFILE_FILENAME
    fallback_path = Path(example_path) if example_path else default_example

    if profile_path.is_file():
        return profile_path.read_text(encoding="utf-8").strip()

    logger.warning(
        "candidate_profile.example_in_use",
        missing=str(profile_path),
        using=str(fallback_path),
        hint="Copy candidate_profile.example.md to candidate_profile.md and edit it.",
    )
    if not fallback_path.is_file():
        raise FileNotFoundError(
            f"No candidate profile at {profile_path} and no example at {fallback_path}"
        )
    return fallback_path.read_text(encoding="utf-8").strip()
