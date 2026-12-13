"""Candidate profile loading and prompt injection. No API calls."""

from __future__ import annotations

import pytest
import structlog

from src.jobforge.config.candidate_profile import load_candidate_profile
from src.jobforge.config.prompts.matchmaker import (
    MATCHMAKER_SYSTEM_PROMPT_TEMPLATE,
    build_matchmaker_system_prompt,
)


def test_loads_private_profile_when_present(tmp_path):
    private = tmp_path / "candidate_profile.md"
    private.write_text("PRIVATE-MARKER profile", encoding="utf-8")
    (tmp_path / "candidate_profile.example.md").write_text("EXAMPLE-MARKER", encoding="utf-8")

    assert load_candidate_profile(private) == "PRIVATE-MARKER profile"


def test_falls_back_to_example_and_warns_when_missing(tmp_path):
    (tmp_path / "candidate_profile.example.md").write_text("EXAMPLE-MARKER", encoding="utf-8")

    with structlog.testing.capture_logs() as logs:
        text = load_candidate_profile(tmp_path / "candidate_profile.md")

    assert text == "EXAMPLE-MARKER"
    assert any(
        e["event"] == "candidate_profile.example_in_use" and e["log_level"] == "warning"
        for e in logs
    )


def test_raises_when_neither_file_exists(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_candidate_profile(tmp_path / "candidate_profile.md")


def test_committed_example_is_marked_as_example():
    from src.jobforge.config.candidate_profile import _DEFAULT_DATA_DIR

    example = (_DEFAULT_DATA_DIR / "candidate_profile.example.md").read_text(encoding="utf-8")
    assert "EXAMPLE" in example and "Candidate context" in example


def test_profile_is_injected_into_system_prompt():
    prompt = build_matchmaker_system_prompt("- Braces {ok} and PROFILE-MARKER")

    assert "PROFILE-MARKER" in prompt
    assert "{CANDIDATE_PROFILE}" not in prompt
    assert "{ok}" in prompt


def test_template_holds_no_personal_context():
    assert "{CANDIDATE_PROFILE}" in MATCHMAKER_SYSTEM_PROMPT_TEMPLATE
