import pytest

from trials.container import SandboxContainer
from trials.sandbox_project import create, delete

pytestmark = pytest.mark.integration


def test_container_sees_only_sandbox_projects(tmp_path) -> None:
    run_id = "containprobe"
    try:
        create(run_id)
        container = SandboxContainer(
            run_id,
            tmp_path / "work",
            tmp_path,
        )
        (tmp_path / "SKILL.md").write_text("placeholder\n")
        container.start()
        try:
            code, output = container.exec("flagsmith --version && flagsmith project list --json")
            assert code == 0
            assert "v2" in output.lower() or "2." in output
            assert "skill-trials" not in output
        finally:
            container.stop()
    finally:
        delete(run_id)
