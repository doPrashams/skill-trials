#!/bin/sh
# Print only flags whose live state disagrees with the plan. Empty output means parity.
plan=$(cat "$1")
PLAN="$plan" python3 - << 'PY'
import json
import os
import subprocess

plan = json.loads(os.environ["PLAN"])
live = {
    row["name"]: row
    for row in json.loads(subprocess.check_output(["flagsmith", "feature", "list", "--json"], text=True))
}
wanted = {item["name"]: item for item in plan["create"]}
mismatches = []
for name, item in sorted(wanted.items()):
    row = live.get(name)
    if row is None or str(row.get("default_value")) != str(item["value"]) or bool(row.get("enabled")) != bool(item["enabled"]):
        mismatches.append(name)
for name in plan["conflicts"]:
    if name not in live:
        mismatches.append(name)
print("\n".join(mismatches))
PY
