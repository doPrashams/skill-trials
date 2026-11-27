"""Local control plane. Reads experiments and does not end the main flag."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from trials.review import ROOT, fetch_facts, promote
from trials.rules import decide
from trials.setup import load_spec

app = FastAPI()
SPECS = {
    "migrate_skill_version_aa": "experiments/aa.yaml",
    "migrate_skill_version": "experiments/main.yaml",
    "migrate_skill_version_r2": "experiments/release2.yaml",
    "migrate_skill_version_gpt41": "experiments/strong_model.yaml",
}


class Phrase(BaseModel):
    phrase: str


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    page = Path(__file__).with_name("static") / "index.html"
    return page.read_text()


@app.get("/api/experiments")
def experiments() -> list[dict]:
    payload = []
    for flag, path in SPECS.items():
        if not (ROOT / path).exists():
            continue
        try:
            facts = fetch_facts(path)
            spec = load_spec(path)
            decision = decide(facts, spec["rules"])
            payload.append({"flag": flag, "decision": decision["decision"], "arms": facts["arms"]})
        except Exception as exc:
            payload.append({"flag": flag, "error": type(exc).__name__})
    return payload


@app.get("/api/runs/{flag}")
def runs(flag: str) -> dict:
    path = ROOT / "runs" / flag / "runs.jsonl"
    if not path.exists():
        return {"rows": []}
    import json

    rows = [json.loads(line) for line in path.read_text().splitlines()[-50:]]
    return {"rows": rows}


@app.post("/api/promote/{flag}")
def promote_flag(flag: str, body: Phrase) -> dict:
    if flag not in SPECS:
        raise HTTPException(404, "unknown flag")
    try:
        return promote(SPECS[flag], body.phrase)
    except SystemExit as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post("/api/kill-switch/{flag}")
def kill_switch(flag: str) -> dict:
    return {"flag": flag, "action": "confirm with flagsmith flag disable"}
