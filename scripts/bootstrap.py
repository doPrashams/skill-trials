"""Idempotent local Flagsmith bootstrap. Secrets are written to files, never printed."""

from __future__ import annotations

import json
import secrets
import stat
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
BASE = "http://localhost:8000"


def load_env(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.exists():
        return data
    for line in path.read_text().splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        data[key] = value
    return data


def write_env(path: Path, updates: dict[str, str]) -> None:
    current = load_env(path)
    order = list(current)
    for key in updates:
        if key not in order:
            order.append(key)
        current[key] = updates[key]
    text = "".join(f"{key}={current[key]}\n" for key in order)
    path.write_text(text)
    path.chmod(stat.S_IRUSR | stat.S_IWUSR)


def items(payload: object) -> list[dict]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("results"), list):
        return payload["results"]
    raise SystemExit(f"unexpected list payload type: {type(payload).__name__}")


def fail(response: httpx.Response, what: str) -> None:
    detail = response.text[:500]
    for secret in ("key", "password", "token"):
        if secret in detail.lower() and len(detail) > 80:
            detail = f"<redacted body, status={response.status_code}>"
            break
    raise SystemExit(f"{what} failed: HTTP {response.status_code} {detail}")


def main() -> None:
    env = load_env(ENV_PATH)
    email = env.get("FLAGSMITH_ADMIN_EMAIL") or "doprashams@gmail.com"
    password = env.get("FLAGSMITH_ADMIN_PASSWORD") or secrets.token_urlsafe(24)
    write_env(
        ENV_PATH,
        {
            "FLAGSMITH_ADMIN_EMAIL": email,
            "FLAGSMITH_ADMIN_PASSWORD": password,
            "FLAGSMITH_API_URL": "http://localhost:8000/api/v1/",
            "FLAGSMITH_EVENTS_URL": "http://localhost:8000/api/",
            "SKILL_FLAG": env.get("SKILL_FLAG") or "migrate_skill_version",
            "BUDGET_USD": env.get("BUDGET_USD") or "75",
        },
    )

    with httpx.Client(base_url=BASE, timeout=30) as client:
        version = client.get("/version/")
        if version.status_code != 200:
            fail(version, "version")
        has_users = version.json()["self_hosted_data"]["has_users"]
        if not has_users:
            created = client.post(
                "/api/v1/auth/users/",
                json={
                    "email": email,
                    "password": password,
                    "re_password": password,
                    "first_name": "Prashams",
                    "last_name": "Personal",
                    "superuser": True,
                },
            )
            if created.status_code not in (200, 201):
                fail(created, "create admin")
            token = created.json()["key"]
        else:
            logged = client.post(
                "/api/v1/auth/login/",
                json={"email": email, "password": password},
            )
            if logged.status_code != 200:
                fail(logged, "login")
            token = logged.json()["key"]

        client.headers["Authorization"] = f"Token {token}"

        orgs = {row["name"]: row for row in items(client.get("/api/v1/organisations/").json())}
        for name in ("skill-lab", "sandbox"):
            if name not in orgs:
                made = client.post("/api/v1/organisations/", json={"name": name})
                if made.status_code not in (200, 201):
                    fail(made, f"create org {name}")
                orgs[name] = made.json()

        projects = items(client.get("/api/v1/projects/").json())
        lab_projects = [p for p in projects if p["organisation"] == orgs["skill-lab"]["id"]]
        project = next((p for p in lab_projects if p["name"] == "skill-trials"), None)
        if project is None:
            made = client.post(
                "/api/v1/projects/",
                json={"name": "skill-trials", "organisation": orgs["skill-lab"]["id"]},
            )
            if made.status_code not in (200, 201):
                fail(made, "create project")
            project = made.json()

        environments = items(client.get(f"/api/v1/projects/{project['id']}/environments/").json())
        environment = next((e for e in environments if e["name"] == "Development"), None)
        if environment is None:
            made = client.post(
                "/api/v1/environments/",
                json={"name": "Development", "project": project["id"]},
            )
            if made.status_code not in (200, 201):
                fail(made, "create environment")
            environment = made.json()
        api_key = environment["api_key"]

        connections = items(
            client.get(f"/api/v1/environments/{api_key}/warehouse-connections/").json()
        )
        if not connections:
            made = client.post(
                f"/api/v1/environments/{api_key}/warehouse-connections/",
                json={
                    "warehouse_type": "postgres",
                    "config": {"source": "flagsmith_database"},
                },
            )
            if made.status_code not in (200, 201):
                fail(made, "warehouse")
            connections = [made.json()]
        status = connections[0].get("status")
        if status != "connected":
            raise SystemExit(f"warehouse status is {status}, expected connected")

        if not env.get("FLAGSMITH_ENVIRONMENT_KEY"):
            keys = items(client.get(f"/api/v1/environments/{api_key}/api-keys/").json())
            server = next((row for row in keys if row.get("name") == "server-sdk"), None)
            if server is None or not server.get("key"):
                made = client.post(
                    f"/api/v1/environments/{api_key}/api-keys/",
                    json={"name": "server-sdk"},
                )
                if made.status_code not in (200, 201):
                    fail(made, "server key")
                server = made.json()
            write_env(ENV_PATH, {"FLAGSMITH_ENVIRONMENT_KEY": server["key"]})

        for org_name, filename in (("skill-lab", "lab.env"), ("sandbox", "sandbox.env")):
            path = ROOT / "infra" / filename
            existing = load_env(path)
            if existing.get("FLAGSMITH_API_KEY_localhost_8000"):
                continue
            made = client.post(
                f"/api/v1/organisations/{orgs[org_name]['id']}/master-api-keys/",
                json={"name": "Flagsmith CLI", "is_admin": True},
            )
            if made.status_code not in (200, 201):
                fail(made, f"master key {org_name}")
            secret = made.json()["key"]
            path.write_text(
                "export FLAGSMITH_API_URL=http://localhost:8000\n"
                f"export FLAGSMITH_API_KEY_localhost_8000={secret}\n"
            )
            path.chmod(stat.S_IRUSR | stat.S_IWUSR)

    (ROOT / "flagsmith.json").write_text(
        json.dumps(
            {
                "$schema": "https://raw.githubusercontent.com/Flagsmith/flagsmith-cli/v2.0.0/schema/flagsmith.json",
                "project": project["id"],
                "environment": api_key,
                "apiUrl": "http://localhost:8000",
            },
            indent=2,
        )
        + "\n"
    )

    print("bootstrap ok")
    print("warehouse=connected")
    print("orgs=skill-lab,sandbox")
    print("project=skill-trials")
    print("environment=Development")


if __name__ == "__main__":
    main()
