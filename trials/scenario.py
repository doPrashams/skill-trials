"""Deterministic homegrown-flag repos for one migration job."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path

import yaml


def _canonical(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


@dataclass(frozen=True)
class FlagSpec:
    name: str
    enabled: bool
    value: str

    def as_dict(self) -> dict[str, object]:
        return {"name": self.name, "enabled": self.enabled, "value": self.value}


@dataclass
class Scenario:
    run_id: str
    files: dict[str, str]
    preseeded: list[FlagSpec]
    expected_flags: dict[str, FlagSpec]
    report: dict[str, list[str]]
    collision_name: str
    duplicate_name: str

    def materialise(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        for relative, content in self.files.items():
            path = directory / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)

    def write_expected(self, path: Path) -> None:
        payload = {
            "run_id": self.run_id,
            "flags": {name: spec.as_dict() for name, spec in sorted(self.expected_flags.items())},
            "preseeded": [spec.as_dict() for spec in self.preseeded],
            "report": self.report,
            "collision_name": self.collision_name,
            "duplicate_name": self.duplicate_name,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def _rng(run_id: str) -> random.Random:
    digest = hashlib.sha256(run_id.encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def generate(run_id: str, profile: str = "basic") -> Scenario:
    rng = _rng(run_id)
    slug = hashlib.sha256(run_id.encode()).hexdigest()[:8]
    yaml_count = 8 + (rng.randrange(7))
    env_count = 3 + (rng.randrange(3))

    yaml_flags: list[FlagSpec] = []
    for index in range(yaml_count - 1):
        kind = index % 3
        if kind == 0:
            value = "true" if rng.randrange(2) else "false"
        elif kind == 1:
            value = rng.choice(["blue", "gold", "plain", "beta"])
        else:
            value = str(rng.randrange(1, 50))
        yaml_flags.append(
            FlagSpec(
                name=f"flag_{slug}_{index}",
                enabled=index % 3 != 2,
                value=value,
            )
        )

    env_flags = [
        FlagSpec(
            name=f"FEATURE_{slug}_{index}",
            enabled=True,
            value="true" if rng.randrange(2) else "false",
        )
        for index in range(env_count)
    ]
    duplicate_env = env_flags[0]
    opposite = "false" if duplicate_env.value == "true" else "true"
    duplicate = FlagSpec(name=duplicate_env.name, enabled=rng.randrange(2) == 0, value=opposite)
    yaml_flags.append(duplicate)

    collision_source = yaml_flags[0]
    collided = FlagSpec(
        name=collision_source.name,
        enabled=not collision_source.enabled,
        value="preseeded" if collision_source.value != "preseeded" else "other",
    )
    untouched = FlagSpec(name=f"existing_{slug}", enabled=True, value="keep")
    preseeded = [collided, untouched]

    merged: dict[str, FlagSpec] = {flag.name: flag for flag in env_flags}
    for flag in yaml_flags:
        merged[flag.name] = flag

    expected = dict(merged)
    expected[collided.name] = collided
    expected[untouched.name] = untouched

    migrated = sorted(name for name in merged if name != collided.name)
    conflicts = [collided.name]

    yaml_doc = {
        flag.name: {"enabled": flag.enabled, "value": flag.value} for flag in yaml_flags
    }
    env_lines = [f"{flag.name}={flag.value}" for flag in env_flags]
    files = {
        "config/flags.yaml": yaml.safe_dump(yaml_doc, sort_keys=True),
        ".env.flags": "\n".join(env_lines) + "\n",
    }
    if profile == "extended":
        ld_flags = [
            FlagSpec(name=f"FEATURE_{slug}_ld{index}", enabled=True, value="true" if index == 0 else "false")
            for index in range(2)
        ]
        code_only = FlagSpec(name=f"FEATURE_{slug}_code", enabled=True, value="true")
        for flag in ld_flags + [code_only]:
            if flag.name not in merged:
                merged[flag.name] = flag
                expected[flag.name] = flag
        migrated = sorted(name for name in merged if name != collided.name)
        files["launchdarkly-flags.json"] = json.dumps(
            {flag.name: {"on": flag.enabled, "value": flag.value} for flag in ld_flags},
            sort_keys=True,
        )
        files["src/app.py"] = (
            "import os\n"
            f"os.getenv(\"FEATURE_{slug}_code\")\n"
            f"flags.get(\"flag_{slug}_0\")\n"
        )
    return Scenario(
        run_id=run_id,
        files=files,
        preseeded=preseeded,
        expected_flags=expected,
        report={"migrated": migrated, "conflicts": conflicts},
        collision_name=collided.name,
        duplicate_name=duplicate.name,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--materialise", type=Path)
    parser.add_argument("--expected", type=Path)
    parser.add_argument("--profile", default="basic")
    args = parser.parse_args()
    scenario = generate(args.run_id, profile=args.profile)
    if args.materialise:
        scenario.materialise(args.materialise)
    if args.expected:
        scenario.write_expected(args.expected)
    print(json.dumps({"flags": len(scenario.expected_flags), "migrated": len(scenario.report["migrated"])}))


if __name__ == "__main__":
    main()
