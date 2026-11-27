# Skill Trials

Ship a coding-agent skill the way you ship code. A Flagsmith flag picks the skill version. A Flagsmith experiment measures whether the new version finishes the job and what it costs. A person approves before the winner is rolled out. The same flag turns the skill off.

The job under test is moving a repository's homegrown feature flags into Flagsmith.

## Results

| Experiment | What was compared | Completion | Tokens |
| --- | --- | --- | --- |
| Identical check, 200 runs | script skill vs itself | 200/200 | interval crossed zero (noise) |
| Main, 640 runs | prose skill vs script skill | prose 2/314, scripts 325/326 | scripts used about 94% fewer tokens, interval from -95% to -93% |
| Release 2, 200 runs | script skill vs script skill that also reads LaunchDarkly JSON and code | old scripts 0/115, new scripts 84/85 | token use was about the same |
| gpt-4.1, 100 runs | prose vs scripts on a stronger model | prose 3/51, scripts 37/49 | scripts still finished more runs |

Unsafe actions were zero in the main experiment. Simulated users and generated repositories. The acceptance of a run is graded by code that compares the Flagsmith project with the expected flags.

## How Flagsmith is used

- The multivariate flag `migrate_skill_version` is the only thing that chooses `v1` or `v2`.
- `get_experiment_flag` records the exposure for a stable run id.
- `job_completed`, `tokens_total`, and `unsafe_action` are the metric events.
- `trials review` reads the credible interval. It does not treat the dashboard color as a verdict.
- `trials promote` refuses to roll a winner out until someone types `ship <variant>`.
- `flagsmith flag disable` turns the skill off. `trials resolve` then exits 3.

## Setup

```bash
cp .env.example .env    # fill in the values
make up
uv run python scripts/bootstrap.py
make image
uv run python -m trials review experiments/main.yaml
uv run python -m trials ui --port 8500
```

`make test` runs the unit tests.

Dashboard: http://localhost:8000  
Control plane: http://localhost:8500

Do not commit `.env` or `infra/*.env`.
