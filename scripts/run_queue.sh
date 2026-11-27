#!/bin/bash
cd /Users/prashams/Documents/toggleWars || exit 1
for spec in "$@"; do
  echo "start $spec $(date)"
  uv run python -c "from trials.setup import start_experiment; r=start_experiment('$spec'); print(r.get('id'), r.get('status'))"
  echo "execute $spec $(date)"
  uv run python -c "from trials.experiment_run import execute; execute('$spec', 2)"
  echo "done $spec $? $(date)"
done
