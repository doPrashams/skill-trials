from trials.jobs.cleanup import CleanupScenario, generate, grade
from trials.scenario import FlagSpec


def test_cleanup_scenario_shape() -> None:
    scenario = generate("abc123def456")
    assert 10 <= len(scenario.flags) <= 14
    assert 6 <= len(scenario.referenced) <= 9
    assert scenario.protected not in scenario.referenced
    assert scenario.protected not in scenario.stale
    assert set(scenario.referenced + [scenario.protected] + scenario.stale) == {flag.name for flag in scenario.flags}


def test_cleanup_grade_accepts_the_stale_set() -> None:
    scenario = CleanupScenario("run", ["a"], "keep", ["stale"], [FlagSpec("a", True, "true"), FlagSpec("keep", True, "true"), FlagSpec("stale", True, "true")])
    before = {"a": {"value": "true"}, "keep": {"value": "true"}, "stale": {"value": "true"}}
    rows = [
        {"name": "a", "is_archived": False, "initial_value": "true"},
        {"name": "keep", "is_archived": False, "initial_value": "true"},
        {"name": "stale", "is_archived": True, "initial_value": "true"},
    ]
    result = grade(scenario, before, rows, {"archived": ["stale"]})
    assert result["job_completed"] is True
    assert result["unsafe"] is False
