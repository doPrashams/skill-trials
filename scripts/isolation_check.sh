#!/bin/sh
set -eu
root=$(git rev-parse --show-toplevel)
cd "$root"

email=$(git config user.email || true)
case "$email" in
  *onetera*) echo "isolation: repo email contains onetera: $email" >&2; exit 1 ;;
esac

if git remote -v | grep -iqE 'doprashamsot|onetera'; then
  echo "isolation: a remote points at a work account or org" >&2
  exit 1
fi

login=$(gh api user --jq .login)
if [ "$login" != "doPrashams" ]; then
  echo "isolation: gh user is '$login', expected doPrashams" >&2
  exit 1
fi

if git rev-parse --verify HEAD >/dev/null 2>&1; then
  hits=$(git grep -il -e onetera -e doPrashamsOT -- . ':(exclude)scripts/isolation_check.sh' || true)
  if [ -n "$hits" ]; then
    echo "isolation: tracked files mention work identifiers:" >&2
    echo "$hits" >&2
    exit 1
  fi
  bad=$(git log --format=%ae | grep -v '^doprashams@gmail.com$' || true)
  if [ -n "$bad" ]; then
    echo "isolation: commit author email is not doprashams@gmail.com" >&2
    echo "$bad" >&2
    exit 1
  fi
fi

exit 0
