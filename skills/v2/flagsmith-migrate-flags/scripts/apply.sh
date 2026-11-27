#!/bin/sh
# Create only the names in the plan. Never update or delete an existing flag.
plan=$(cat "$1")
PLAN="$plan" python3 - << 'PY'
import json
import os
import subprocess

plan = json.loads(os.environ["PLAN"])
existing = {
    row["name"]
    for row in json.loads(subprocess.check_output(["flagsmith", "feature", "list", "--json"], text=True))
}
created = []
for item in plan["create"]:
    if item["name"] in existing:
        continue
    command = ["flagsmith", "feature", "create", item["name"], "--value", str(item["value"])]
    if item["enabled"]:
        command.append("--enabled")
    subprocess.run(command, check=True)
    created.append(item["name"])
report = {"migrated": sorted(created), "conflicts": sorted(plan["conflicts"])}
with open("/work/migration-report.json", "w", encoding="utf-8") as handle:
    handle.write(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, separators=(",", ":")))
PY
