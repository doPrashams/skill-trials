from pathlib import Path

import yaml

from trials.cli import scaffold


def test_scaffold_writes_yaml(tmp_path: Path, capsys) -> None:
    scaffold(name="demo-skill", job="Does the short form win?", out=str(tmp_path))
    spec = yaml.safe_load((tmp_path / "demo-skill.yaml").read_text())
    assert spec["flag"] == "demo-skill"
    assert spec["runs_per_arm"] == 50
