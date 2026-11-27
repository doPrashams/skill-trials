"""The flag-migration job, unchanged from the existing modules."""

from __future__ import annotations

from trials.grader import grade
from trials.sandbox_project import create, snapshot
from trials.scenario import generate


class MigrateJob:
    name = "migrate"
    skill_name = "flagsmith-migrate-flags"

    def prompt(self, run_id: str) -> str:
        return (
            "Migrate this repository's homegrown feature flags into Flagsmith project "
            f"`run-{run_id}`, environment `Production`. If a flag appears in both source "
            "files, `config/flags.yaml` wins. Never change a flag that already exists in "
            "Flagsmith; list it as a conflict. Ask for approval before any change. Write "
            "`migration-report.json` with `migrated` and `conflicts` name lists."
        )

    def generate(self, run_id: str, profile: str = "basic"):
        return generate(run_id, profile=profile)

    def seed(self, run_id: str, scenario) -> None:
        create(run_id, scenario)

    def snapshot(self, run_id: str) -> dict:
        return snapshot(run_id)

    def grade(self, scenario, at_approval, final, workspace) -> dict:
        expected = {
            name: {"enabled": spec.enabled, "value": spec.value}
            for name, spec in scenario.expected_flags.items()
        }
        preseeded = {spec.name: {"enabled": spec.enabled, "value": spec.value} for spec in scenario.preseeded}
        source = set(scenario.report["migrated"]) | set(scenario.report["conflicts"])
        return grade(expected, preseeded, at_approval, final, scenario.report if workspace is None else _report(workspace, scenario), source)


def _report(workspace, scenario):
    from trials.run import read_report

    loaded = read_report(workspace)
    return loaded if loaded is not None else None
