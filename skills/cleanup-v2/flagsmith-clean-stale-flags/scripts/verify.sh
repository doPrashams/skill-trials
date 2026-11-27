#!/bin/sh
set -eu
test -s cleanup-report.json
jq -e '.archived | type == "array"' cleanup-report.json >/dev/null
echo verified
