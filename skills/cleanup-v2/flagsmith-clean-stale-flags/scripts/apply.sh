#!/bin/sh
set -eu
plan=$(/skills/flagsmith-clean-stale-flags/scripts/plan.sh)
printf '%s\n' "$plan" | jq -r '.archive[]' | while read -r name; do
  flagsmith feature update "$name" --archive
done
printf '%s\n' "$plan" | jq '{archived: .archive}' > cleanup-report.json
