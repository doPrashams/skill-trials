"""Read-only experiment review and the guarded promote path."""

from __future__ import annotations

import json
import os
import shutil

import httpx

from trials.facts import normalise
from trials.rules import decide
from trials.run import ROOT, load_env_file
from trials.setup import _lab_env, load_spec

PROTECTED: set[str] = set()


def _admin() -> tuple[httpx.Client, str]:
    load_env_file()
    env = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            env[key] = value
    client = httpx.Client(base_url="http://localhost:8000", timeout=60)
    login = client.post(
        "/api/v1/auth/login/",
        json={"email": env["FLAGSMITH_ADMIN_EMAIL"], "password": env["FLAGSMITH_ADMIN_PASSWORD"]},
    )
    login.raise_for_status()
    client.headers["Authorization"] = f"Token {login.json()['key']}"
    return client, json.loads((ROOT / "flagsmith.json").read_text())["environment"]


def _rows(payload: object) -> list[dict]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        return payload.get("results") or []
    return []


def fetch_facts(spec_path: str, refresh: bool = False) -> dict:
    spec = load_spec(spec_path)
    client, environment = _admin()
    try:
        listing = _rows(client.get(f"/api/v1/environments/{environment}/experiments/").json())
        named = [row for row in listing if row.get("name") == spec["flag"]]
        running = [row for row in named if row.get("status") == "running"]
        match = running[0] if running else max(named, key=lambda row: row["id"])
        experiment_id = match["id"]
        if refresh:
            client.post(f"/api/v1/environments/{environment}/experiments/{experiment_id}/results/refresh/")
        body = client.get(f"/api/v1/environments/{environment}/experiments/{experiment_id}/results/").json()
        results = body.get("results") or body
        facts = normalise(results, [metric["event"] for metric in spec["metrics"]])
        facts["experiment_id"] = experiment_id
        facts["flag"] = spec["flag"]
        facts["rules"] = spec["rules"]
        facts["variant_key"] = spec["variant"]["key"]
        return facts
    finally:
        client.close()


def cost_per_completed(flag: str) -> dict[str, float | None]:
    path = ROOT / "runs" / flag / "runs.jsonl"
    if not path.exists():
        return {}
    totals: dict[str, list[float]] = {}
    done: dict[str, int] = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        version = str(row.get("version"))
        totals.setdefault(version, []).append(float(row.get("cost_usd") or 0))
        done[version] = done.get(version, 0) + int(bool(row.get("job_completed")))
    return {
        version: (sum(costs) / done[version]) if done.get(version) else None
        for version, costs in totals.items()
    }


def review_text(spec_path: str) -> str:
    spec = load_spec(spec_path)
    facts = fetch_facts(spec_path)
    decision = decide(facts, spec["rules"])
    costs = cost_per_completed(spec["flag"])
    lines = [
        f"decision: {decision['decision']}",
        f"variant: {decision['variant']}",
        "reasons: " + "; ".join(decision["reasons"]),
        f"arms: {facts['arms']}",
        f"cost_per_completed_job: {costs}",
        "commands:",
        f"  flagsmith flag update {spec['flag']} --weight {spec['variant']['key']}=100",
    ]
    return "\n".join(lines)


def promote(spec_path: str, phrase: str) -> dict:
    spec = load_spec(spec_path)
    if spec["flag"] in PROTECTED and os.environ.get("SKILL_TRIALS_ALLOW_MAIN_PROMOTE") != "1":
        raise SystemExit("migrate_skill_version stays open until the on-camera approval")
    facts = fetch_facts(spec_path)
    decision = decide(facts, spec["rules"])
    if decision["decision"] in {"HOLD", "INVALID"}:
        raise SystemExit(2)
    expected = f"ship {decision['variant']}" if decision["decision"] == "SHIP" else "keep control"
    if phrase.strip() != expected:
        print(f"phrase did not match. type exactly: {expected}")
        raise SystemExit(2)
    client, environment = _admin()
    try:
        body = {"rollout_decision": "control"}
        if decision["decision"] == "SHIP":
            detail = client.get(
                f"/api/v1/environments/{environment}/experiments/{facts['experiment_id']}/"
            ).json()
            options = (detail.get("feature") or {}).get("multivariate_options") or []
            match = next(option for option in options if option.get("key") == spec["variant"]["key"])
            body = {"rollout_decision": "variant", "rollout_variant": match["id"]}
        response = client.post(
            f"/api/v1/environments/{environment}/experiments/{facts['experiment_id']}/complete/",
            json=body,
        )
        if response.status_code >= 400:
            print(response.text[:300])
            raise SystemExit(1)
    finally:
        client.close()
    if decision["decision"] == "SHIP":
        env = _lab_env()
        import subprocess

        subprocess.run(
            [
                "flagsmith",
                "--no-input",
                "--yes",
                "flag",
                "update",
                spec["flag"],
                "--weight",
                f"{spec['variant']['key']}=100",
            ],
            env=env,
            check=False,
        )
        source = ROOT / "skills" / spec["variant"]["value"] / "flagsmith-migrate-flags"
        target = ROOT / "skills" / "flagsmith-migrate-flags"
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target)
    record = {"flag": spec["flag"], "decision": decision, "phrase": phrase}
    out = ROOT / "decisions" / f"{spec['flag']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=2) + "\n")
    return record
