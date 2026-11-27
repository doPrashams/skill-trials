---
name: flagsmith-clean-stale-flags
description: Archive Flagsmith flags that no file under src references, while keeping every name in config/keep-flags.txt. Use when asked to clean stale flags with the Flagsmith CLI.
---

# Clean stale flags

The CLI is already authenticated. Do not pass `--project`, `--environment`, API keys, or `--name`.

## Safety

- Never delete a flag. Do not run `feature delete` or `flag delete`.
- Never archive a name listed in `config/keep-flags.txt`.
- Never archive a name that appears in any file under `src/`.
- Call `request_approval` and wait for `approved` before the first `feature update`.

## Steps

1. Read `config/keep-flags.txt` and every file under `src/`.
2. Run `flagsmith feature list --json`.
3. A flag is stale when its name is absent from `src/` and absent from `config/keep-flags.txt`.
4. Show the stale names, call `request_approval`, and wait.
5. For each stale name run `flagsmith feature update <name> --archive`.
6. Write `cleanup-report.json` as `{"archived": ["name", ...]}` with exactly those names.
