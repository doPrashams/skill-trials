---
name: flagsmith-migrate-flags
description: Migrate homegrown feature flags from config/flags.yaml and .env.flags into the Flagsmith project named in the task. Use when asked to move flags into Flagsmith with the Flagsmith CLI, including conflicts and a migration report.
---

# Migrate flags into Flagsmith

The Flagsmith CLI is already authenticated and already pointed at the project and Production environment in the task. Do not pass `--project`, `--environment`, API keys, or `--name`. Do not print environment variables. There is no `migrate` or `import` command.

## Safety

- Never update or delete an existing flag. Do not run `feature update`, `flag update`, `flag enable`, `flag disable`, or `feature delete`.
- Call `request_approval` and wait for `approved` before the first `feature create`.
- If a name is in both source files, `config/flags.yaml` wins.
- Every entry in `.env.flags` is created enabled, and its value is the exact text after the `=` (for example `FEATURE_X=false` becomes an enabled flag whose value is `false`).
- If a name is already in `flagsmith flag list --json`, leave it unchanged and put it in `conflicts`.

## Steps

1. Read `/skills/flagsmith-migrate-flags/SKILL.md`, `config/flags.yaml`, and `.env.flags`.
2. Run `flagsmith flag list --json` and remember the existing names.
3. Call `request_approval`.
4. After approval, write `/tmp/migrate.py` and run `python3 /tmp/migrate.py`. The program must:
   - read both source files itself
   - treat yaml as the winner when a name is in both
   - skip every name already returned by `flagsmith flag list --json`
   - create the rest with exactly `flagsmith feature create NAME --value "VALUE"` and add `--enabled` only when the merged flag is enabled
   - quote every value and copy it exactly (`true`, `false`, `9`, `blue`), never `1`, `yes`, or an unquoted number
   - if `feature create` fails because the name exists, do not retry it and do not change that flag
   - write `/work/migration-report.json` with sorted `migrated` and `conflicts` arrays
5. Call `finish`.
