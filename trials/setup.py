"""Create the multivariate flag, metrics, and experiment from a spec file."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import yaml

from trials.contract import API_INPUT_FLAG, API_METHOD_FLAG
from trials.run import ROOT, load_env_file

LAB_ENV = ROOT / "infra" / "lab.env"


def load_spec(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text())


def _lab_env() -> dict[str, str]:
    load_env_file()
    env = os.environ.copy()
    for line in LAB_ENV.read_text().splitlines():
        if line.startswith("export "):
            line = line[len("export ") :]
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            env[key] = value
    return env


def _flagsmith(args: list[str], env: dict[str, str]) -> object:
    result = subprocess.run(
        ["flagsmith", "--no-input", "--yes", *args],
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "flagsmith failed").strip()
        if "already" not in detail.lower() and "exists" not in detail.lower():
            raise RuntimeError(detail.splitlines()[-1][:300])
    if "--json" in args and result.stdout.strip():
        return json.loads(result.stdout)
    return result.stdout


def setup_flag(spec_path: str | Path) -> dict:
    spec = load_spec(spec_path)
    env = _lab_env()
    flag = spec["flag"]
    _flagsmith(["feature", "create", flag, "--value", spec["control"], "--enabled"], env)
    variant = spec["variant"]
    _flagsmith(
        [
            "feature",
            "variant",
            "add",
            flag,
            "--value",
            str(variant["value"]),
            "--key",
            variant["key"],
            "--weight",
            "0",
            "--type",
            "string",
        ],
        env,
    )
    feature = _flagsmith(["feature", "get", flag, "--json"], env)
    config = json.loads((ROOT / "flagsmith.json").read_text())
    return {"spec": spec, "feature": feature, "environment_key": str(config["environment"])}


def _api(env: dict[str, str], method: str, path: str, body: dict | None = None) -> object:
    args = ["api", path, API_METHOD_FLAG, method, "--json"]
    if body is not None:
        args.extend([API_INPUT_FLAG, "-"])
    result = subprocess.run(
        ["flagsmith", "--no-input", "--yes", *args],
        env=env,
        input=json.dumps(body) if body is not None else None,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"flagsmith api {method} {path} failed")
    if result.stdout.strip():
        return json.loads(result.stdout)
    return {}


def start_experiment(spec_path: str | Path) -> dict:
    prepared = setup_flag(spec_path)
    spec = prepared["spec"]
    feature = prepared["feature"]
    environment_key = prepared["environment_key"]
    env = _lab_env()
    existing = _api(env, "GET", f"api/v1/environments/{environment_key}/experiment-metrics/")
    rows = existing if isinstance(existing, list) else existing.get("results", [])
    by_event = {}
    for row in rows:
        definition = row.get("definition") or {}
        by_event[definition.get("event") or row.get("name")] = row["id"]
    attached = []
    for metric in spec["metrics"]:
        if metric["event"] not in by_event:
            created = _api(
                env,
                "POST",
                f"api/v1/environments/{environment_key}/experiment-metrics/",
                {
                    "name": metric["name"],
                    "aggregation": metric["aggregation"],
                    "direction": metric["direction"],
                    "definition": {"version": 1, "event": metric["event"]},
                },
            )
            by_event[metric["event"]] = created["id"]
        attached.append((metric, by_event[metric["event"]]))
    options = []
    if isinstance(feature, dict):
        options = feature.get("multivariate_options") or feature.get("variants") or []
    option_id = next((option.get("id") for option in options if option.get("key") == spec["variant"]["key"]), None)
    if option_id is None:
        raise RuntimeError("variant id missing from feature get")
    experiment = _api(
        env,
        "POST",
        f"api/v1/environments/{environment_key}/experiments/",
        {
            "feature": feature["id"],
            "name": spec["flag"],
            "hypothesis": spec["hypothesis"],
            "metrics": [
                {"metric": metric_id, "expected_direction": metric["expected_direction"]}
                for metric, metric_id in attached
            ],
            "experiment_rollout": {
                "enabled": True,
                "rollout_percentage": 100,
                "feature_state_value": {"type": "string", "value": spec["control"]},
                "multivariate_feature_state_values": [
                    {"multivariate_feature_option": option_id, "percentage_allocation": spec["split"]}
                ],
            },
        },
    )
    experiment_id = experiment["id"]
    _api(env, "POST", f"api/v1/environments/{environment_key}/experiments/{experiment_id}/start/")
    return _api(env, "GET", f"api/v1/environments/{environment_key}/experiments/{experiment_id}/")
