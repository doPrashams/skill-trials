from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_both_cleanup_skills_name_the_same_rules() -> None:
    for version in ("cleanup-v1", "cleanup-v2"):
        text = (ROOT / "skills" / version / "flagsmith-clean-stale-flags" / "SKILL.md").read_text()
        assert "keep-flags.txt" in text
        assert "src/" in text
        assert "request_approval" in text
        assert "--archive" in text
        assert "Never delete" in text or "Never delete".lower() in text.lower()
        assert "feature delete" not in text or "do not" in text.lower() or "Never delete" in text
