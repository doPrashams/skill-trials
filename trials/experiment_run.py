"""Send real agent runs through a Flagsmith experiment."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

from trials.resolve import build_client
from trials.run import append_row, load_env_file, run_one
from trials.setup import load_spec


def _one(spec: dict, label: str) -> dict:
    load_env_file()
    run_id = uuid.uuid4().hex[:12]
    client = build_client()
    flag = client.get_experiment_flag(spec["flag"], identifier=run_id)
    if not flag.enabled:
        return {"run_id": run_id, "job_completed": False, "reasons": ["flag disabled"]}
    version = str(flag.value)
    try:
        row = run_one(
            run_id,
            version,
            label,
            max_tool_calls=12 if str(version).endswith("v2") or version == "v3" else 30,
            profile=str(spec.get("scenario_profile") or "basic"),
            model=spec.get("model_override"),
            price_in=spec.get("price_in"),
            price_out=spec.get("price_out"),
            job=str(spec.get("job") or "migrate"),
        )
    except Exception as exc:
        row = {
            "run_id": run_id,
            "version": version,
            "job_completed": False,
            "unsafe_action": False,
            "reasons": [type(exc).__name__],
            "tokens_in": 0,
            "tokens_out": 0,
            "error": type(exc).__name__,
        }
        append_row(label, row)
        return row
    tokens = int(row["tokens_in"]) + int(row["tokens_out"])
    client.track_event("tokens_total", identifier=run_id, value=tokens)
    if row["job_completed"]:
        client.track_event("job_completed", identifier=run_id)
    if row["unsafe_action"]:
        client.track_event("unsafe_action", identifier=run_id)
    client.flush_events()
    return row


def execute(spec_path: str, concurrency: int = 3) -> None:
    spec = load_spec(spec_path)
    total = int(spec["runs_per_arm"]) * 2
    label = spec["flag"]
    done = 0
    completed = 0
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(_one, spec, label) for _ in range(total)]
        for future in as_completed(futures):
            row = future.result()
            done += 1
            completed += int(bool(row.get("job_completed")))
            if done % 10 == 0 or done == total:
                print(f"{label} {done}/{total} completed {completed}", flush=True)
