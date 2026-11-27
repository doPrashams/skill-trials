"""One Flagsmith organisation, project, and environment per migration run.

Self-hosted Flagsmith's free plan allows one project per organisation, so each
run gets its own organisation. Credentials stay in .cache and are never printed.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import tempfile
from pathlib import Path

import httpx

from trials.scenario import Scenario, _canonical, generate

ROOT = Path(__file__).resolve().parents[1]


def project_name(run_id: str) -> str:
    return f"run-{run_id}"


def _creds_path(run_id: str) -> Path:
    return ROOT / ".cache" / "runs" / f"{run_id}.json"


def _read_creds(run_id: str) -> dict[str, str]:
    return json.loads(_creds_path(run_id).read_text())


def _write_creds(run_id: str, payload: dict[str, str]) -> None:
    path = _creds_path(run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload))
    path.chmod(stat.S_IRUSR | stat.S_IWUSR)


def _admin_env() -> dict[str, str]:
    data: dict[str, str] = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        data[key] = value
    return data


_TOKEN = ""


def _client() -> httpx.Client:
    global _TOKEN
    env = _admin_env()
    client = httpx.Client(base_url="http://localhost:8000", timeout=30)
    if not _TOKEN:
        login = client.post(
            "/api/v1/auth/login/",
            json={"email": env["FLAGSMITH_ADMIN_EMAIL"], "password": env["FLAGSMITH_ADMIN_PASSWORD"]},
        )
        login.raise_for_status()
        _TOKEN = login.json()["key"]
    client.headers["Authorization"] = f"Token {_TOKEN}"
    return client


def _all_rows(client: httpx.Client, url: str) -> list[dict]:
    rows: list[dict] = []
    while url:
        payload = client.get(url)
        payload.raise_for_status()
        body = payload.json()
        rows.extend(_rows(body))
        url = body.get("next") if isinstance(body, dict) else None
    return rows


def _rows(payload: object) -> list[dict]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("results"), list):
        return payload["results"]
    raise RuntimeError(f"unexpected list payload: {type(payload).__name__}")


def create(run_id: str, scenario: Scenario | None = None) -> Scenario:
    scenario = scenario or generate(run_id)
    name = project_name(run_id)
    client = _client()
    try:
        org = client.post("/api/v1/organisations/", json={"name": name})
        if org.status_code not in (200, 201):
            raise RuntimeError(f"create organisation failed: HTTP {org.status_code}")
        org_id = org.json()["id"]
        master = client.post(
            f"/api/v1/organisations/{org_id}/master-api-keys/",
            json={"name": "run", "is_admin": True},
        )
        if master.status_code not in (200, 201):
            raise RuntimeError(f"create master key failed: HTTP {master.status_code}")
        project = client.post("/api/v1/projects/", json={"name": name, "organisation": org_id})
        if project.status_code not in (200, 201):
            raise RuntimeError(f"create project failed: HTTP {project.status_code}")
        project_id = project.json()["id"]
        environment = client.post(
            "/api/v1/environments/",
            json={"name": "Production", "project": project_id},
        )
        if environment.status_code not in (200, 201):
            raise RuntimeError(f"create environment failed: HTTP {environment.status_code}")
        _write_creds(
            run_id,
            {
                "org_id": str(org_id),
                "project_id": str(project_id),
                "environment_key": environment.json()["api_key"],
                "master_key": master.json()["key"],
            },
        )
        for flag in scenario.preseeded:
            made = client.post(
                f"/api/v1/projects/{project_id}/features/",
                json={
                    "name": flag.name,
                    "default_enabled": flag.enabled,
                    "initial_value": flag.value,
                },
            )
            if made.status_code not in (200, 201):
                raise RuntimeError(f"create feature failed: HTTP {made.status_code}")
    finally:
        client.close()
    return scenario


def snapshot(run_id: str) -> dict[str, dict[str, object]]:
    creds = _read_creds(run_id)
    client = _client()
    try:
        names = {
            row["id"]: row["name"]
            for row in _all_rows(client, f"/api/v1/projects/{creds['project_id']}/features/")
        }
        states: dict[str, dict[str, object]] = {}
        for row in _all_rows(client, f"/api/v1/environments/{creds['environment_key']}/featurestates/"):
            feature = row.get("feature")
            feature_name = str(feature.get("name") if isinstance(feature, dict) else names.get(feature, feature))
            states[feature_name] = {
                "enabled": bool(row.get("enabled")),
                "value": _canonical(row.get("feature_state_value")),
            }
        return states
    finally:
        client.close()


def delete(run_id: str) -> None:
    path = _creds_path(run_id)
    if not path.exists():
        return
    creds = _read_creds(run_id)
    client = _client()
    try:
        client.delete(f"/api/v1/organisations/{creds['org_id']}/")
    finally:
        client.close()
        path.unlink(missing_ok=True)


def cli_create_flag(run_id: str, name: str, enabled: bool, value: str) -> None:
    creds = _read_creds(run_id)
    config = Path(tempfile.mkdtemp(prefix="flagsmith-run-")) / "flagsmith.json"
    config.write_text("{}\n")
    env = os.environ.copy()
    env["FLAGSMITH_API_URL"] = "http://localhost:8000"
    env["FLAGSMITH_API_KEY_localhost_8000"] = creds["master_key"]
    env["FLAGSMITH_CONFIG_PATH"] = str(config)
    env.pop("FLAGSMITH_ENVIRONMENT", None)
    env.pop("FLAGSMITH_PROJECT", None)
    args = [
        "flagsmith",
        "--no-input",
        "--yes",
        "--organisation",
        project_name(run_id),
        "--project",
        project_name(run_id),
        "--environment",
        creds["environment_key"],
        "feature",
        "create",
        name,
        "--value",
        value,
    ]
    if enabled:
        args.append("--enabled")
    result = subprocess.run(args, env=env, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        raise RuntimeError("feature create failed")


def container_env(run_id: str) -> dict[str, str]:
    creds = _read_creds(run_id)
    return {
        "FLAGSMITH_API_URL": "http://host.docker.internal:8000",
        "FLAGSMITH_API_KEY_host_docker_internal_8000": creds["master_key"],
        "FLAGSMITH_ORGANISATION": project_name(run_id),
        "FLAGSMITH_PROJECT": project_name(run_id),
        "FLAGSMITH_ENVIRONMENT": creds["environment_key"],
    }
