import pytest

from trials.sandbox_project import create, delete, snapshot

pytestmark = pytest.mark.integration


def test_create_snapshot_delete() -> None:
    run_id = "phase2probe"
    try:
        scenario = create(run_id)
        state = snapshot(run_id)
        assert len(state) == 2
        for flag in scenario.preseeded:
            assert state[flag.name]["enabled"] is flag.enabled
            assert state[flag.name]["value"] == flag.value
    finally:
        delete(run_id)
