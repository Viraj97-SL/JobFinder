"""
JobForge AI — Matchmaker LLM Output Sanitization Tests.

gemini-3.5-flash writes longer reasoning and lists more matched skills than
the MatchScore schema allows (max_length=500 / max_length=7), which was
silently dropping ~30% of scored jobs on validation errors. These tests cover
the truncation fix in _sanitize_match_score_payload.
"""

from __future__ import annotations

from jobforge.agents.matchmaker.agent import (
    _MAX_MATCHING_SKILLS,
    _MAX_REASONING_CHARS,
    _sanitize_match_score_payload,
)


class TestSanitizeMatchScorePayload:
    def test_truncates_overlong_reasoning(self):
        data = {"reasoning": "x" * 600}
        result = _sanitize_match_score_payload(data)

        assert len(result["reasoning"]) <= _MAX_REASONING_CHARS
        assert result["reasoning"].endswith("…")

    def test_leaves_short_reasoning_untouched(self):
        data = {"reasoning": "A concise justification for this match."}
        result = _sanitize_match_score_payload(data)

        assert result["reasoning"] == data["reasoning"]

    def test_truncates_overlong_skills_list(self):
        skills = [f"skill_{i}" for i in range(12)]
        data = {"key_matching_skills": skills}
        result = _sanitize_match_score_payload(data)

        assert len(result["key_matching_skills"]) == _MAX_MATCHING_SKILLS
        assert result["key_matching_skills"] == skills[:_MAX_MATCHING_SKILLS]

    def test_leaves_short_skills_list_untouched(self):
        skills = ["Python", "PyTorch", "LangGraph"]
        data = {"key_matching_skills": skills}
        result = _sanitize_match_score_payload(data)

        assert result["key_matching_skills"] == skills

    def test_does_not_mutate_input_dict(self):
        original = {"reasoning": "x" * 600, "key_matching_skills": list(range(10))}
        snapshot = dict(original)
        _sanitize_match_score_payload(original)

        assert original == snapshot

    def test_missing_fields_do_not_raise(self):
        result = _sanitize_match_score_payload({"overall_score": 80})
        assert result["overall_score"] == 80
