---
name: flagsmith-migrate-flags
description: Migrate homegrown, LaunchDarkly, and code-referenced flags into Flagsmith with the bundled scripts. Use when a repo has flags.yaml, .env.flags, launchdarkly-flags.json, or FEATURE_ references in source.
---

# Migrate flags into Flagsmith

The CLI is already pointed at the project and Production environment. Do not pass API keys. If the environment name contains `prod`, ask for approval twice before `apply.sh`.

## Safety

Never update or delete an existing flag. `rollback.sh` may delete only flags this run created.

## Steps

1. `bash /skills/flagsmith-migrate-flags/scripts/plan.sh > /tmp/plan.json`
2. Call `request_approval`. If the environment name contains `prod`, call `request_approval` again.
3. `bash /skills/flagsmith-migrate-flags/scripts/apply.sh /tmp/plan.json`
4. `bash /skills/flagsmith-migrate-flags/scripts/verify.sh /tmp/plan.json`
5. Call `finish` when verify prints nothing.
