"""Resolve the skill version from the lab experiment flag."""

from __future__ import annotations

import os
import sys

from flagsmith import EventProcessorConfig, Flagsmith

from trials.run import load_env_file


def build_client() -> Flagsmith:
    load_env_file()
    return Flagsmith(
        environment_key=os.environ["FLAGSMITH_ENVIRONMENT_KEY"],
        api_url=os.environ["FLAGSMITH_API_URL"],
        enable_events=True,
        event_processor_config=EventProcessorConfig(
            events_api_url=os.environ["FLAGSMITH_EVENTS_URL"],
            max_buffer_items=100,
        ),
    )


def resolve(identity: str, client: Flagsmith | None = None, flag: str | None = None) -> str:
    load_env_file()
    flag_name = flag or os.environ.get("SKILL_FLAG", "migrate_skill_version")
    try:
        flags = client or build_client()
        flag = flags.get_experiment_flag(flag_name, identifier=identity)
    except Exception as exc:
        print(f"flagsmith unreachable: {type(exc).__name__}", file=sys.stderr)
        raise SystemExit(4) from exc
    if not getattr(flag, "enabled", False):
        print("skill disabled by flag")
        raise SystemExit(3)
    version = str(flag.value)
    print(version)
    return version
