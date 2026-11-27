from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_skill_format() -> None:
    for version, limit in (("v1", 150), ("v1b", 150), ("v2", 80), ("v3", 80)):
        _check(ROOT / "skills" / version / "flagsmith-migrate-flags", limit)


def _check(skill: Path, limit: int) -> None:
    text = (skill / "SKILL.md").read_text()
    assert text.startswith("---\n")
    _, front, body = text.split("---", 2)
    meta = {}
    for line in front.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    assert meta["name"] == skill.name
    assert meta["name"].replace("-", "a").isalnum()
    assert not meta["name"].startswith("-") and not meta["name"].endswith("-")
    assert "--" not in meta["name"]
    assert 1 <= len(meta["description"]) <= 1024
    assert len(text.splitlines()) <= limit
    assert "```" not in body
