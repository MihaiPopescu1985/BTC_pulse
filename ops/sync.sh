#!/usr/bin/env bash
#
# Bring the datasets up to date and publish them on `main`, unattended.
#
# Meant for cron, hourly. A full parse takes hours, so most ticks find a run
# already going and do nothing; that is the normal case, not a failure.
#
#   ops/sync.sh [--check] <worktree> [log]
#
# `--check` runs every guard and stops before the parse, printing to the
# terminal instead of the log. A setup that is wrong -- the wrong venv, a drive
# unmounted, a key that cannot push -- is worth finding in a second rather than
# six hours in, or at three in the morning in a log nobody is reading.
#
# The worktree is a checkout kept permanently on `main`, separate from the one
# the maintainer works in. Separate because the two would otherwise fight: an
# hourly job that checks out a branch in a tree somebody is editing will
# eventually stash work in the middle of an edit.
#
# It publishes nothing but `datasets/`. If anything else in the tree has
# changed, the run stops rather than guess what the change was for.

set -euo pipefail

CHECK=no
if [ "${1:-}" = "--check" ]; then CHECK=yes; shift; fi

WORKTREE="${1:?usage: ops/sync.sh [--check] <worktree> [log]}"
LOG="${2:-${XDG_STATE_HOME:-$HOME/.local/state}/btc-pulse-sync.log}"
LOCK="${XDG_RUNTIME_DIR:-/tmp}/btc-pulse-sync.lock"
BRANCH="main"
# A wedged run must not hold the lock for ever, or every later tick is a
# no-op and the sync quietly stops. Long enough for a full parse from cold.
DEADLINE="20h"

if [ "$CHECK" = no ]; then
  mkdir -p "$(dirname "$LOG")"
  exec >>"$LOG" 2>&1
fi

say() { printf '%s  %s\n' "$(date -Is)" "$*"; }
stop() { say "STOP: $*"; exit 1; }

# One run at a time. `flock -n` returns immediately rather than queueing a
# backlog of hourly ticks behind a parse that is still going.
exec 9>"$LOCK"
if ! flock -n 9; then
  say "a sync is already running; this tick does nothing"
  exit 0
fi

say "--- sync starting in $WORKTREE"

[ -d "$WORKTREE/.git" ] || [ -f "$WORKTREE/.git" ] || stop "$WORKTREE is not a git worktree"
cd "$WORKTREE"

PYTHON="$WORKTREE/.venv/bin/python"
[ -x "$PYTHON" ] || stop "no venv at $WORKTREE/.venv -- see ops/README.md"

# datagen is installed editable, so the interpreter decides which checkout it
# writes to. If this venv is pinned to another one, the sync would publish
# into the maintainer's tree and this worktree would commit nothing.
ROOT="$("$PYTHON" -c 'from datagen.paths import REPO_ROOT; print(REPO_ROOT)')"
[ "$ROOT" = "$WORKTREE" ] || stop "this venv writes to $ROOT, not $WORKTREE"

HERE="$(git rev-parse --abbrev-ref HEAD)"
[ "$HERE" = "$BRANCH" ] || stop "on $HERE, not $BRANCH"

# The drives the parse reads. Unmounted, datagen would either fail halfway or
# find nothing to do and report success; neither is worth a commit.
for drive in \
  "$("$PYTHON" -c 'from datagen.paths import DEFAULT_BLOCKS_DIR as d; print(d)')" \
  "$("$PYTHON" -c 'from datagen.paths import DEFAULT_DATABASE_DIR as d; print(d)')"
do
  [ -d "$drive" ] || stop "$drive is not mounted"
done

# Anything outside datasets/ is somebody's work, not the sync's.
STRAY="$(git status --porcelain -- . ':(exclude)datasets' | head -5)"
[ -z "$STRAY" ] || stop "the tree has changes outside datasets/:
$STRAY"

git fetch --quiet origin "$BRANCH" || stop "cannot reach origin"
git merge --ff-only "origin/$BRANCH" || stop "$BRANCH has diverged from origin; a person should look"

if [ "$CHECK" = yes ]; then
  # The one guard a dry run can only ask about: whether the key is there and
  # the remote will take a write. `--dry-run` sends no objects.
  if git push --quiet --dry-run origin "$BRANCH"; then
    say "a push would be accepted"
  else
    stop "cannot push: no usable credentials for $(git remote get-url origin)"
  fi
  say "every check passed; the parse was not run"
  exit 0
fi

say "running the sync"
timeout "$DEADLINE" "$PYTHON" -m datagen || stop "the sync failed or ran past $DEADLINE"

if [ -z "$(git status --porcelain -- datasets)" ]; then
  say "the datasets did not change; nothing to publish"
  exit 0
fi

# The datasets are the product, so they are tested before they are published
# rather than after somebody notices. Seconds, against a parse of hours.
say "checking the datasets"
"$PYTHON" -m pytest datagen -q >/dev/null || stop "datagen's tests fail; publishing nothing"

LAST="$("$PYTHON" -c '
import json
from datagen.paths import DATASETS_DIR
print(json.load(open(DATASETS_DIR / "catalog.json"))["datasets"][0]["coverage"]["last_day"])
')"

git add -- datasets
git commit --quiet --message "chore: data sync through $LAST" \
  --message "Written by ops/sync.sh on a schedule. Only datasets/ is touched." \
  || stop "nothing staged after all"

git push --quiet origin "$BRANCH" || stop "the commit is made but the push failed"
say "published $(git rev-parse --short HEAD): data through $LAST"
