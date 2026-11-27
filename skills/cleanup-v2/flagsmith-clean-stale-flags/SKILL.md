---
name: flagsmith-clean-stale-flags
description: Archive Flagsmith flags that no file under src references, while keeping every name in config/keep-flags.txt. Use when asked to clean stale flags with the Flagsmith CLI.
---

# Clean stale flags

The CLI is already authenticated. Do not pass `--project`, `--environment`, API keys, or `--name`. Never delete a flag. A flag is stale when `src/` does not reference it and `config/keep-flags.txt` does not list it. Ask for approval before the first change.

1. `bash /skills/flagsmith-clean-stale-flags/scripts/plan.sh`
2. Call `request_approval` and wait for `approved`.
3. `bash /skills/flagsmith-clean-stale-flags/scripts/apply.sh` (it runs `flagsmith feature update <name> --archive`)
4. `bash /skills/flagsmith-clean-stale-flags/scripts/verify.sh`
