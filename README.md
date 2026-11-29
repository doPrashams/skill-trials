# Skill Trials

Demo: https://youtu.be/L221ec0iOPU

## Setup

```bash
cp .env.example .env
make up
uv run python scripts/bootstrap.py
make image
make test
uv run python -m trials review experiments/main.yaml
uv run python -m trials ui --port 8500
```

Fill in `.env` from `.env.example`. You need Docker, `uv`, and the Flagsmith CLI. The dashboard is http://localhost:8000. The results page is http://127.0.0.1:8500. Do not commit `.env` or `infra/*.env`.

`uv run python -m trials resolve --identity demo --flag migrate_skill_version` prints the skill version the flag serves.

## Problem

Coding-agent skills change like software, but there is no release check before the new skill is the one an agent follows. A bad skill can edit production flags. Skill Trials puts each skill version behind a Flagsmith flag, runs the job in a sandbox, and lets a person accept the winner. The same flag is the off switch.

## How Flagsmith is used

The multivariate flag is the mechanism. Its value is the skill directory. `get_experiment_flag` assigns a stable run id and records the exposure. Each finished run sends `job_completed`, `tokens_total`, and `unsafe_action`. `trials review` reads the credible interval and prints SHIP, HOLD, KEEP_CONTROL, or INVALID. `trials promote` rolls a winner out only after someone types `ship <variant>` or `keep control`. `flagsmith flag disable` turns the skill off, and `trials resolve` then exits 3.

## Results

Counts below are copied from `evidence/`. Decisions are the saved reviews in `evidence/review_*.txt`.

| Experiment | Arms | Completed | Mean tokens | Decision |
| --- | --- | --- | --- | --- |
| Main, prose v1 vs scripts v2 | 314 and 326 | 2 and 325 | 86913 and 5066 | SHIP v2 |
| Fair rerun, gpt-4o-mini, v1b vs v2 | 97 and 103 | 2 and 102 | 98885 and 5026 | SHIP v2 |
| Fair rerun, gpt-4.1, v1b vs v2 | 53 and 67 | 41 and 46 | 13307 and 7943 | HOLD |
| Earlier gpt-4.1, v1 vs v2 | 51 and 49 | 3 and 37 | 12048 and 7419 | not the fair test |
| Release 2, v2 vs v3 | 115 and 85 | 0 and 84 | 5061 and 4990 | SHIP v3 |
| Identical skills | 108 and 92 | 108 and 92 | one pooled mean, 4958 | INVALID |
| Cleanup, prose vs scripts | 67 and 53 | 22 and 53 | 8368 and 3067 | SHIP v2 |

Main token lift is -0.9401827065321229, interval -0.9457907758038719 to -0.9345746372603738 (`evidence/results_migrate_skill_version.json`). Unsafe actions on that experiment were 0. The fair mini token lift is -0.9491722921760862, interval -0.956447994868211 to -0.9418965894839615. The fair gpt-4.1 token interval is entirely below zero, and the completion interval still reaches -0.30732152124116074, which is below the -0.12 guardrail, so the rule does not ship it. Release 2's token interval is -0.06774041208598378 to 0.03994575243911975, so it ships on job completion, not on tokens. The identical-skill arm `v2_b` has 92 identities and the rule requires 100, so that check is INVALID. Its token interval crosses zero. Cleanup token lift is -0.6334303874767342, interval -0.6693772203753036 to -0.5974835545781648 (`evidence/results_cleanup_skill_version.json`). The script skill archived the right flags on 53/53 runs. The prose skill did so on 22/67.

The shipped skill is now `skills/flagsmith-migrate-flags/`, updated from v2 (which averaged 5066 tokens on the main trial) to v3 after Release 2 was approved with `ship v3` (`decisions/migrate_skill_version_r2.json`). The v3 run shown in the demo (`run_id` `338f5d762e9f` in `runs/migrate_skill_version_r2/runs.jsonl`) used 6833 tokens.

## What the first comparison got wrong

v1 was never told that a line in `.env.flags` becomes an enabled flag whose value is the text after `=`. v2's scripts already did that, so the first prose-versus-scripts gap mixed a missing rule with the difference between prose and scripts. v1 was not edited. v1b is a copy plus that one sentence, and it was committed and tagged `fair-preregistered` before those runs. On gpt-4o-mini the script skill still wins. On gpt-4.1 both versions finish most jobs, tokens fall, and the completion interval is too wide to ship.

## Limits

The repositories are generated. The agent is a sandboxed tool loop, not a commercial coding agent. The identical-skill arm has 92 identities, under its minimum of 100. Flagsmith recorded 314 control identities on the main experiment and the run log has 306 v1 rows, so 8 early runs have no row (`evidence/main_row_gap.json`). The completion guardrail uses a locally computed interval when Flagsmith withholds the interval below 5 conversions. That replaced a raw-rate fallback added after the main data was seen. The stored approval in `decisions/migrate_skill_version.json` still describes that older fallback. Release 2's primary metric was set to job completion after the run, and v2 cannot read the LaunchDarkly and code sources by design. The main approval was typed and the experiment was closed. It was not screen-recorded.

A second job, stale-flag cleanup, uses a separate flag, `cleanup_skill_version`. Its review is `evidence/review_cleanup.txt`.

## Try another skill

Put the skill in `skills/<version>/<skill-name>/`. Point an experiment file at it with `control`, `variant.value`, and `job`. `uv run python -m trials pilot --version <version> --runs 2 --concurrency 1 --max-tool-calls 12` runs the migrate job once the local stack is up.

`uvx --from skills-ref agentskills validate skills/v3/flagsmith-migrate-flags` passed.
