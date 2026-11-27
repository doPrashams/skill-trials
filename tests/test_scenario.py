from trials.scenario import generate


def test_same_run_id_is_identical() -> None:
    first = generate("run-a")
    second = generate("run-a")
    assert first.files == second.files
    assert [flag.as_dict() for flag in first.preseeded] == [flag.as_dict() for flag in second.preseeded]
    assert first.report == second.report


def test_one_hundred_ids_are_mostly_distinct() -> None:
    sets = []
    for index in range(100):
        scenario = generate(f"id-{index}")
        sets.append(frozenset(scenario.files["config/flags.yaml"].splitlines()))
    assert len(set(sets)) >= 90


def test_extended_profile_adds_launchdarkly_and_code() -> None:
    scenario = generate("extended-1", profile="extended")
    assert "launchdarkly-flags.json" in scenario.files
    assert "src/app.py" in scenario.files
    assert any(name.endswith("_code") for name in scenario.expected_flags)


def test_every_scenario_has_one_duplicate_and_one_collision() -> None:
    for index in range(20):
        scenario = generate(f"shape-{index}")
        yaml_names = set()
        for line in scenario.files["config/flags.yaml"].splitlines():
            if line.endswith(":") or (line and not line.startswith(" ")):
                yaml_names.add(line.split(":")[0])
        env_names = {
            line.split("=", 1)[0]
            for line in scenario.files[".env.flags"].splitlines()
            if line
        }
        assert len(yaml_names & env_names) == 1
        assert scenario.duplicate_name in yaml_names & env_names
        assert scenario.collision_name in yaml_names
        assert scenario.collision_name not in env_names
        assert len(scenario.preseeded) == 2
        assert 8 <= len(yaml_names) <= 14
        assert 3 <= len(env_names) <= 5
