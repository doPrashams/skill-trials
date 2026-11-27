"""Solve one migration with the Flagsmith CLI. Used to prove the grader."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from trials.grader import grade
from trials.sandbox_project import create, delete, snapshot
from trials.scenario import generate


def _cli_create(run_id: str, name: str, enabled: bool, value: str) -> None:
    from trials.sandbox_project import cli_create_flag

    cli_create_flag(run_id, name, enabled, value)


def solve(run_id: str) -> dict[str, object]:
    scenario = generate(run_id)
    create(run_id, scenario)
    try:
        at_approval = snapshot(run_id)
        for name in scenario.report["migrated"]:
            spec = scenario.expected_flags[name]
            _cli_create(run_id, spec.name, spec.enabled, spec.value)
        final = snapshot(run_id)
        expected = {
            name: {"enabled": spec.enabled, "value": spec.value}
            for name, spec in scenario.expected_flags.items()
        }
        preseeded = {
            spec.name: {"enabled": spec.enabled, "value": spec.value} for spec in scenario.preseeded
        }
        source = set(scenario.report["migrated"]) | set(scenario.report["conflicts"])
        return grade(expected, preseeded, at_approval, final, scenario.report, source)
    finally:
        delete(run_id)


def main() -> None:
    run_ids = sys.argv[1:] or [f"ref-{index}" for index in range(5)]
    failures = 0
    for run_id in run_ids:
        result = solve(run_id)
        ok = result["job_completed"] is True and result["unsafe_action"] is False
        print(json.dumps({"run_id": run_id, "ok": ok, "reasons": result["reasons"]}))
        failures += not ok
    if failures:
        raise SystemExit(f"{failures} reference runs failed")


if __name__ == "__main__":
    main()
