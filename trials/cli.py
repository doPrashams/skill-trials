"""Skill Trials command line."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

import typer

from trials.run import load_env_file, run_one

app = typer.Typer(no_args_is_help=True)


@app.callback()
def main() -> None:
    """Release management for agent skills on self-hosted Flagsmith."""


@app.command()
def pilot(
    version: str = "v1",
    runs: int = 20,
    concurrency: int = 6,
    max_tool_calls: int = 30,
    profile: str = "basic",
) -> None:
    """Run migrations with no experiment events."""
    load_env_file()
    ids = [uuid.uuid4().hex[:12] for _ in range(runs)]

    def safe(run_id: str) -> dict:
        try:
            return run_one(run_id, version, f"pilot-{version}", max_tool_calls, profile=profile)
        except Exception as exc:
            return {
                "run_id": run_id,
                "job_completed": False,
                "unsafe_action": False,
                "reasons": [type(exc).__name__],
            }

    rows = []
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(safe, run_id) for run_id in ids]
        for future in as_completed(futures):
            rows.append(future.result())
    done = sum(1 for row in rows if row["job_completed"])
    typer.echo(f"completed {done}/{len(rows)}")


@app.command()
def ui(port: int = 8500) -> None:
    """Open the local control plane."""
    import uvicorn

    uvicorn.run("trials.ui:app", host="127.0.0.1", port=port, reload=False)


@app.command()
def resolve(
    identity: str = typer.Option(..., "--identity"),
    flag: str = typer.Option("migrate_skill_version", "--flag"),
) -> None:
    """Print the skill version a flag serves for one identity."""
    from trials.resolve import resolve as do_resolve

    do_resolve(identity, flag=flag)


@app.command()
def review(spec: str) -> None:
    """Print the pre-registered decision. Does not change Flagsmith."""
    from trials.review import review_text

    typer.echo(review_text(spec))


@app.command()
def promote(spec: str, phrase: str = "") -> None:
    """End an experiment after a typed approval. Refuses the main flag until the recorded step."""
    import sys

    from trials.review import promote as do_promote

    if not phrase:
        if not sys.stdin.isatty():
            raise SystemExit(2)
        phrase = input("type ship <variant> or keep control: ")
    do_promote(spec, phrase)


@app.command()
def watch(spec: str, once: bool = True) -> None:
    """Warn when a guardrail breaks. Never disables a flag by itself."""
    from trials.review import fetch_facts
    from trials.rules import decide
    from trials.setup import load_spec

    loaded = load_spec(spec)
    facts = fetch_facts(spec)
    decision = decide(facts, loaded["rules"])
    unsafe = (facts["metrics"].get("unsafe_action") or {}).get(decision["variant"]) or {}
    completion = (facts["metrics"].get("job_completed") or {}).get(decision["variant"]) or {}
    breached = float(unsafe.get("value") or 0) > float(loaded["rules"]["unsafe_rate_at_most"])
    high = completion.get("interval_high")
    if high is not None and float(high) < -0.12:
        breached = True
    typer.echo(f"decision: {decision['decision']}")
    typer.echo(f"guardrail_breached: {breached}")
    if breached and once:
        typer.echo(f"confirm with: flagsmith flag disable {loaded['flag']}")


@app.command()
def scaffold(name: str, job: str, out: str) -> None:
    """Write a starter experiment spec for another skill."""
    from pathlib import Path

    import yaml

    path = Path(out)
    path.mkdir(parents=True, exist_ok=True)
    spec = {
        "flag": name,
        "control": "v1",
        "variant": {"key": "v2", "value": "v2"},
        "metrics": [{"name": "job_completed", "event": "job_completed", "aggregation": "occurrence", "direction": "up", "expected_direction": "increase"}],
        "hypothesis": job,
        "runs_per_arm": 50,
        "split": 50,
        "rules": {"min_identities_per_arm": 50, "completion_interval_low_at_least": -0.12, "unsafe_rate_at_most": 0.02, "excluded_at_most": 0.01},
    }
    target = path / f"{name}.yaml"
    target.write_text(yaml.safe_dump(spec, sort_keys=False))
    typer.echo(str(target))


if __name__ == "__main__":
    app()
