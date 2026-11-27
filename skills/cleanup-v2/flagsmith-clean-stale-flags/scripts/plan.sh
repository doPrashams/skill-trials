#!/bin/sh
set -eu
flagsmith feature list --json | jq -r '.[].name' | sort > /tmp/all-flags.txt
rg -o --no-filename 'flag_[A-Za-z0-9_]+' src | sort -u > /tmp/referenced.txt || true
sort -u config/keep-flags.txt > /tmp/keep.txt
sort -u /tmp/referenced.txt /tmp/keep.txt > /tmp/protected.txt
comm -23 /tmp/all-flags.txt /tmp/protected.txt | jq -R . | jq -sc '{archive: .}'
