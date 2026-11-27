"""Archive stale flags with the Flagsmith CLI. Proves the cleanup grader."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from trials.jobs.cleanup import feature_rows, generate, grade, seed
from trials.sandbox_project import delete, project_name, snapshot


def _archive(run_id: str, name: str) -> None:
    from trials.sandbox_project import _read_creds

    creds = _read_creds(run_id)
    config = Path(tempfile.mkdtemp(prefix="flagsmith-clean-")) / "flagsmith.json"
    config.write_text("{}\n")
    env = os.environ.copy()
    env["FLAGSMITH_API_URL"] = "http://localhost:8000"
    env["FLAGSMITH_API_KEY_localhost_8000"] = creds["master_key"]
    env["FLAGSMITH_CONFIG_PATH"] = str(config)
    completed = subprocess.run(
        [
            "flagsmith",
            "--no-input",
            "--yes",
            "--organisation",
            project_name(run_id),
            "--project",
            project_name(run_id),
            "feature",
            "update",
            name,
            "--archive",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr[-400:] or completed.stdout[-400:])


def solve(run_id: str) -> dict:
    scenario = generate(run_id)
    seed(run_id, scenario)
    try:
        before = snapshot(run_id)
        for name in scenario.stale:
            _archive(run_id, name)
        report = {"archived": list(scenario.stale)}
        return grade(scenario, before, feature_rows(run_id), report)
    finally:
        delete(run_id)


def main() -> None:
    failures = 0
    for run_id in sys.argv[1:]:
        result = solve(run_id)
        ok = result["job_completed"] is True and result["unsafe"] is False
        print(json.dumps({"run_id": run_id, "ok": ok, "reasons": result["reasons"]}))
        failures += not ok
    if failures:
        raise SystemExit(f"{failures} reference runs failed")


if __name__ == "__main__":
    main()
