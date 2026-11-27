#!/bin/sh
# One compact JSON object: name -> {enabled, value}. Yaml wins over .env.flags.
python3 - << 'PY'
import json
from pathlib import Path

import yaml

merged = {}
env_path = Path("/work/.env.flags")
if env_path.exists():
    for line in env_path.read_text().splitlines():
        if not line or "=" not in line:
            continue
        name, value = line.split("=", 1)
        merged[name] = {"enabled": True, "value": value}
yaml_path = Path("/work/config/flags.yaml")
if yaml_path.exists():
    document = yaml.safe_load(yaml_path.read_text()) or {}
    for name, row in document.items():
        merged[name] = {"enabled": bool(row.get("enabled")), "value": str(row.get("value"))}
print(json.dumps(merged, sort_keys=True, separators=(",", ":")))
PY
