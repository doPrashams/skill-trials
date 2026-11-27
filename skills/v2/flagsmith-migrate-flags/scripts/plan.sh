#!/bin/sh
# Inventory minus flags that already exist. One JSON line: create, conflicts.
inventory=$(/skills/flagsmith-migrate-flags/scripts/inventory.sh)
existing=$(flagsmith feature list --json | jq -c '[.[].name]')
INVENTORY="$inventory" EXISTING="$existing" python3 - << 'PY'
import json
import os

inventory = json.loads(os.environ["INVENTORY"])
existing = set(json.loads(os.environ["EXISTING"]))
create = [
    {"name": name, "enabled": row["enabled"], "value": row["value"]}
    for name, row in sorted(inventory.items())
    if name not in existing
]
conflicts = sorted(name for name in inventory if name in existing)
print(json.dumps({"create": create, "conflicts": conflicts}, separators=(",", ":")))
PY
