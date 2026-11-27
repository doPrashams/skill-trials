#!/bin/sh
python3 - << 'PY'
import json
from pathlib import Path
import yaml

merged = {}
env_path = Path("/work/.env.flags")
if env_path.exists():
    for line in env_path.read_text().splitlines():
        if line and "=" in line:
            name, value = line.split("=", 1)
            merged[name] = {"enabled": True, "value": value}
ld_path = Path("/work/launchdarkly-flags.json")
if ld_path.exists():
    for name, row in json.loads(ld_path.read_text()).items():
        merged.setdefault(name, {"enabled": bool(row.get("on", True)), "value": str(row.get("value"))})
src = Path("/work/src")
if src.exists():
    import re
    text = "\n".join(path.read_text() for path in src.rglob("*.py"))
    for name in re.findall(r'FEATURE_[A-Za-z0-9_]+', text):
        merged.setdefault(name, {"enabled": True, "value": "true"})
yaml_path = Path("/work/config/flags.yaml")
if yaml_path.exists():
    for name, row in (yaml.safe_load(yaml_path.read_text()) or {}).items():
        merged[name] = {"enabled": bool(row.get("enabled")), "value": str(row.get("value"))}
print(json.dumps(merged, sort_keys=True, separators=(",", ":")))
PY
