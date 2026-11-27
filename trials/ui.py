"""Local control plane for the running experiments."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from trials.review import ROOT, fetch_facts, promote
from trials.rules import decide
from trials.setup import load_spec

app = FastAPI()


class Phrase(BaseModel):
    phrase: str


def _specs() -> dict[str, str]:
    found = {}
    for path in sorted((ROOT / "experiments").glob("*.yaml")):
        spec = load_spec(str(path))
        found[spec["flag"]] = str(path.relative_to(ROOT))
    return found


def _cli_env() -> dict[str, str]:
    env = os.environ.copy()
    lab = ROOT / "infra" / "lab.env"
    if lab.exists():
        for line in lab.read_text().splitlines():
            text = line.removeprefix("export ").strip()
            if not text or text.startswith("#") or "=" not in text:
                continue
            key, value = text.split("=", 1)
            env[key.strip()] = value.strip().strip('"')
    return env


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (Path(__file__).with_name("static") / "index.html").read_text()


def _local(flag: str) -> dict:
    path = ROOT / "runs" / flag / "runs.jsonl"
    versions: dict[str, dict[str, int]] = {}
    runs = completed = 0
    if path.exists():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            runs += 1
            done = int(bool(row.get("job_completed")))
            completed += done
            bucket = versions.setdefault(str(row.get("version")), {"runs": 0, "completed": 0})
            bucket["runs"] += 1
            bucket["completed"] += done
    return {"runs": runs, "completed": completed, "versions": versions}


def _card(flag: str, path: str) -> dict:
    spec = load_spec(path)
    variant = spec.get("variant") or {}
    card = {
        "flag": flag,
        "hypothesis": spec.get("hypothesis") or "",
        "control": spec.get("control"),
        "variant": variant.get("value"),
        "ship_phrase": "ship " + str(variant.get("key") or ""),
        "local": _local(flag),
    }
    try:
        facts = fetch_facts(path)
        decision = decide(facts, spec["rules"])
        card.update(
            {
                "decision": decision["decision"],
                "reasons": decision["reasons"],
                "arms": facts["arms"],
                "interval_source": decision.get("interval_source"),
            }
        )
    except Exception as exc:
        card["error"] = type(exc).__name__
        card["decision"] = "NOT_STARTED"
        card["reasons"] = ["This trial has not started."]
    return card


@app.get("/api/experiments")
def experiments() -> list[dict]:
    return [_card(flag, path) for flag, path in _specs().items()]


@app.get("/api/runs/{flag}")
def runs(flag: str) -> dict:
    path = ROOT / "runs" / flag / "runs.jsonl"
    if not path.exists():
        return {"rows": []}
    rows = [json.loads(line) for line in path.read_text().splitlines()[-50:]]
    return {"rows": rows}


@app.get("/api/runs/{flag}/{run_id}")
def transcript(flag: str, run_id: str) -> dict:
    path = ROOT / "runs" / flag / "transcripts" / f"{run_id}.json"
    if not path.exists():
        raise HTTPException(404, "no transcript")
    return {"transcript": json.loads(path.read_text())}


@app.post("/api/promote/{flag}")
def promote_flag(flag: str, body: Phrase) -> dict:
    specs = _specs()
    if flag not in specs:
        raise HTTPException(404, "unknown flag")
    try:
        return promote(specs[flag], body.phrase)
    except SystemExit as exc:
        if isinstance(exc.code, str):
            detail = exc.code
        elif exc.code == 2:
            detail = "This trial is not ready to ship."
        else:
            detail = "Flagsmith refused the change."
        raise HTTPException(409, detail) from exc


@app.post("/api/kill-switch/{flag}")
def kill_switch(flag: str, body: Phrase) -> dict:
    action, _, named = body.phrase.strip().partition(" ")
    if action not in {"disable", "enable"} or named != flag:
        raise HTTPException(409, f"type exactly: disable {flag}")
    completed = subprocess.run(
        ["flagsmith", "--yes", "--no-input", "flag", action, flag],
        cwd=ROOT,
        env=_cli_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise HTTPException(502, (completed.stderr or completed.stdout)[-300:])
    from trials.resolve import resolve

    try:
        version = resolve("off-switch-check", flag=flag)
        code = 0
    except SystemExit as exc:
        version = None
        code = int(exc.code or 1)
    return {"flag": flag, "action": action, "exit_code": code, "version": version}
