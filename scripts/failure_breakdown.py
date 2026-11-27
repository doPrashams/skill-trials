"""Summarise why runs failed, one JSON file per experiment."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def kind(row: dict) -> str:
    if row.get("error"):
        return "harness error: " + str(row["error"])
    if row.get("job_completed"):
        return "ok"
    names = []
    for reason in row.get("reasons") or []:
        names.append(str(reason).split(":", 1)[0])
    return " + ".join(sorted(set(names))) or "unspecified"


def breakdown(flag: str) -> dict:
    path = ROOT / "runs" / flag / "runs.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    versions: dict[str, dict] = {}
    for row in rows:
        version = str(row.get("version"))
        bucket = versions.setdefault(version, {"runs": 0, "completed": 0, "tokens": 0, "cost": 0.0, "at_cap": 0, "failures": Counter()})
        bucket["runs"] += 1
        bucket["completed"] += int(bool(row.get("job_completed")))
        bucket["tokens"] += int(row.get("tokens_in") or 0) + int(row.get("tokens_out") or 0)
        bucket["cost"] += float(row.get("cost_usd") or 0)
        calls = int(row.get("tool_calls") or 0)
        limit = 12 if version in {"v2", "v3"} else 30
        bucket["at_cap"] += int(calls >= limit)
        if not row.get("job_completed"):
            bucket["failures"][kind(row)] += 1
    out = {}
    for version, bucket in versions.items():
        runs = bucket["runs"] or 1
        done = bucket["completed"]
        out[version] = {
            "runs": bucket["runs"],
            "completed": done,
            "mean_tokens": round(bucket["tokens"] / runs),
            "cost_per_completed_job": (bucket["cost"] / done) if done else None,
            "share_at_tool_call_cap": round(bucket["at_cap"] / runs, 3),
            "failures": dict(bucket["failures"].most_common()),
        }
    return out


def main() -> None:
    flag = sys.argv[1]
    print(json.dumps(breakdown(flag), indent=2))


if __name__ == "__main__":
    main()
