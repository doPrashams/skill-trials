import pytest

from trials.review import promote


def test_main_experiment_stays_open(tmp_path) -> None:
    spec = tmp_path / "main.yaml"
    spec.write_text("flag: migrate_skill_version\ncontrol: v1\nvariant:\n  key: v2\n  value: v2\nmetrics: []\nrules: {}\n")
    with pytest.raises(SystemExit, match="on-camera"):
        promote(str(spec), "ship v2")


def test_hold_refuses(monkeypatch, tmp_path) -> None:
    spec = tmp_path / "hold.yaml"
    spec.write_text("flag: other\ncontrol: v1\nvariant:\n  key: v2\n  value: v2\nmetrics: []\nrules:\n  min_identities_per_arm: 10\n  completion_interval_low_at_least: -0.12\n  unsafe_rate_at_most: 0.02\n  excluded_at_most: 0.01\n")
    monkeypatch.setattr(
        "trials.review.fetch_facts",
        lambda path: {"arms": {"control": 10, "v2": 10}, "metrics": {"tokens_total": {"v2": {"interval_low": -1, "interval_high": 1}}, "job_completed": {"v2": {"interval_low": -0.2, "interval_high": 0.2, "value": 1}}, "unsafe_action": {"v2": {"value": 0}}}, "sample_ratio_mismatch": False, "excluded_identities": 0, "experiment_id": 1},
    )
    with pytest.raises(SystemExit) as caught:
        promote(str(spec), "ship v2")
    assert caught.value.code == 2
