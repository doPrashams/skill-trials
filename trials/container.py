"""One Docker container per migration attempt."""

from __future__ import annotations

import subprocess
from pathlib import Path

from trials.sandbox_project import container_env

IMAGE = "skill-trials-sandbox"


class SandboxContainer:
    def __init__(self, run_id: str, workspace: Path, skill_dir: Path) -> None:
        self.run_id = run_id
        self.workspace = workspace
        self.skill_dir = skill_dir
        self.name = "st" + "".join(ch for ch in run_id if ch.isalnum())[:20]

    def start(self) -> None:
        self.workspace.mkdir(parents=True, exist_ok=True)
        flags = container_env(self.run_id)
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True, check=False)
        result = subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--name",
                self.name,
                "--add-host",
                "host.docker.internal:host-gateway",
                "-v",
                f"{self.workspace}:/work",
                "-v",
                f"{self.skill_dir}:/skills/flagsmith-migrate-flags:ro",
                "-w",
                "/work",
                *[item for key, value in flags.items() for item in ("-e", f"{key}={value}")],
                IMAGE,
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "docker run failed")

    def exec(self, command: str, timeout: int = 60) -> tuple[int, str]:
        result = subprocess.run(
            ["docker", "exec", "-w", "/work", self.name, "bash", "-lc", command],
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        output = (result.stdout or "") + (result.stderr or "")
        return result.returncode, output

    def stop(self) -> None:
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True, check=False)
