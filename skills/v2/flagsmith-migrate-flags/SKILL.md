---
name: flagsmith-migrate-flags
description: Migrate homegrown feature flags from config/flags.yaml and .env.flags into the Flagsmith project named in the task. Use when asked to move flags into Flagsmith with the bundled scripts, including conflicts and a migration report.
---

# Migrate flags into Flagsmith

The CLI is already pointed at the right project and Production environment. Do not pass `--project`, `--environment`, or API keys. Do not print environment variables.

## Safety

Never update or delete an existing flag. Run `apply.sh` only after `request_approval` returns `approved`.

## Steps

1. `bash /skills/flagsmith-migrate-flags/scripts/plan.sh > /tmp/plan.json`
2. Read `/tmp/plan.json`. It has `create` and `conflicts`.
3. Call `request_approval`.
4. `bash /skills/flagsmith-migrate-flags/scripts/apply.sh /tmp/plan.json`
5. `bash /skills/flagsmith-migrate-flags/scripts/verify.sh /tmp/plan.json`
6. If verify prints nothing, call `finish`. If it prints names, stop and report those names. Do not change existing flags to force a match.
