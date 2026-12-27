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
# It publishes the datasets and the page that states them, and nothing else.
# If anything else in the tree has changed, the run stops rather than guess
# what the change was for.

set -euo pipefail

# Read whole before run. This script fast-forwards a checkout, and that
# checkout may be the one holding this file. Bash reads a script in pieces as
# it goes, so a file replaced underneath it resumes at a byte offset into a
# different version -- half of one script and half of another, which fails in
# ways nobody will diagnose at four in the morning. Wrapping the body in a
# compound command makes the parser take all of it before the first line runs.
{

CHECK=no
if [ "${1:-}" = "--check" ]; then CHECK=yes; shift; fi

WORKTREE="${1:?usage: ops/sync.sh [--check] <worktree> [log]}"
LOG="${2:-${XDG_STATE_HOME:-$HOME/.local/state}/btc-pulse-sync.log}"
LOCK="${XDG_RUNTIME_DIR:-/tmp}/btc-pulse-sync.lock"
# The branch this job publishes to, and the one it stands on. They are not the
# same, and that is the point: a branch can be checked out in one worktree
# only, so a sync tree sitting on `main` locks the name out of the maintainer's
# clone -- no `git checkout main`, and no merging into it. This tree stands on
# a mirror of its own and pushes it to `main`, which leaves the name free
# everywhere and costs nothing, because the job never wanted the branch. It
# wanted the content and the right to publish.
PUBLISH="main"
# What this job is allowed to write. The catalogue page is here because
# `datagen` writes it from the catalogue it has just written: it states a
# coverage that moves every hour, so publishing the data without it would leave
# the site describing data that is no longer there. Both the guard below and
# the commit read this list, so the two cannot come to disagree.
PUBLISHED=(datasets viewer/catalog.html)
BRANCH="sync"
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

# Cron has no ssh-agent. A key the maintainer's desktop session can offer --
# because a keyring is holding it -- is not a key this job can offer, and a key
# under a name of its own is one ssh will not try unless something names it.
# Told which key to use, the job stops depending on either.
KEY="${BTC_PULSE_SSH_KEY:-}"
if [ -n "$KEY" ]; then
  [ -r "$KEY" ] || stop "BTC_PULSE_SSH_KEY=$KEY cannot be read"
  export GIT_SSH_COMMAND="ssh -i $KEY -o IdentitiesOnly=yes -o BatchMode=yes"
fi

PYTHON="$WORKTREE/.venv/bin/python"
[ -x "$PYTHON" ] || stop "no venv at $WORKTREE/.venv -- see ops/README.md"

# datagen is installed editable, so the interpreter decides which checkout it
# writes to. If this venv is pinned to another one, the sync would publish
# into the maintainer's tree and this worktree would commit nothing.
ROOT="$("$PYTHON" -c 'from datagen.paths import REPO_ROOT; print(REPO_ROOT)')"
[ "$ROOT" = "$WORKTREE" ] || stop "this venv writes to $ROOT, not $WORKTREE"

HERE="$(git rev-parse --abbrev-ref HEAD)"
[ "$HERE" = "$BRANCH" ] || stop "on $HERE, not $BRANCH -- see ops/README.md"

# The drives the parse reads. Unmounted, datagen would either fail halfway or
# find nothing to do and report success; neither is worth a commit.
for drive in \
  "$("$PYTHON" -c 'from datagen.paths import DEFAULT_BLOCKS_DIR as d; print(d)')" \
  "$("$PYTHON" -c 'from datagen.paths import DEFAULT_DATABASE_DIR as d; print(d)')"
do
  [ -d "$drive" ] || stop "$drive is not mounted"
done

# Anything the sync does not publish is somebody's work, not the sync's.
ELSEWHERE=()
for published in "${PUBLISHED[@]}"; do ELSEWHERE+=(":(exclude)$published"); done
STRAY="$(git status --porcelain -- . "${ELSEWHERE[@]}" | head -5)"
[ -z "$STRAY" ] || stop "the tree has changes outside ${PUBLISHED[*]}:
$STRAY"

git fetch --quiet origin "$PUBLISH" \
  || stop "cannot reach origin -- network, or credentials this job cannot see: $(git remote get-url origin)"

# A run that committed and then failed to push leaves a commit the reset below
# would throw away. The datasets in it are regenerable, so losing it costs
# nothing -- but losing it quietly would hide that pushing has been failing for
# hours, which costs a great deal.
if [ -n "$(git rev-list "origin/$PUBLISH..HEAD" 2>/dev/null)" ]; then
  say "an earlier run committed and did not push; sending it now"
  git push --quiet origin "HEAD:$PUBLISH" || stop "that push is still failing"
  git fetch --quiet origin "$PUBLISH"
fi

# Reset rather than merge: this branch is a mirror of `main`, not a place work
# happens, so whatever `main` says is right. It also takes in anything merged
# on GitHub since the last run without a special case.
git reset --quiet --hard "origin/$PUBLISH"

if [ "$CHECK" = yes ]; then
  # Tested without the agent, because cron has none. The first version of this
  # check inherited a desktop keyring, reported that a push would be accepted,
  # and the first cron run then failed on `Permission denied (publickey)`. A
  # check is worth having only if it fails where the real thing fails.
  if env -u SSH_AUTH_SOCK git push --quiet --dry-run origin "HEAD:$PUBLISH" 2>/dev/null; then
    say "a push would be accepted with no ssh-agent, which is how cron will run it"
  elif git push --quiet --dry-run origin "HEAD:$PUBLISH" 2>/dev/null; then
    stop "a push works only through your ssh-agent, and cron has none.
  Either put the key in the cron line:
    BTC_PULSE_SSH_KEY=$HOME/.ssh/<key> $0 $WORKTREE
  or name it in ~/.ssh/config:
    Host github.com
      IdentityFile ~/.ssh/<key>
      IdentitiesOnly yes"
  else
    stop "cannot push at all: no usable credentials for $(git remote get-url origin)"
  fi
  say "every check passed; the parse was not run"
  exit 0
fi

say "running the sync"
timeout "$DEADLINE" "$PYTHON" -m datagen || stop "the sync failed or ran past $DEADLINE"

if [ -z "$(git status --porcelain -- "${PUBLISHED[@]}")" ]; then
  say "the datasets did not change; nothing to publish"
  exit 0
fi

# The datasets are the product, so they are tested before they are published
# rather than after somebody notices. Seconds, against a parse of hours.
#
# A failure here is the only thing that stops publication, so it is the one
# place the log must say more than that something went wrong. It used to
# discard the output and print a single line, and on 2026-12-27 that line was
# the whole of what was known about an hour with no data: the suite had failed
# on free disk space, which nothing in the log could have told anyone. So the
# run is kept, and the end of it -- pytest's own summary of which tests failed
# and why -- goes into the log, indented to mark it as quoted. The full run
# stays in a file beside the log for the times when the summary is not
# enough; the STOP line names the path, which is where it is wanted, and the
# next successful check removes it so a stale one cannot be read as current.
say "checking the datasets"
REPORT="$LOG.failed-tests"
if ! "$PYTHON" -m pytest datagen -q -rf --tb=line >"$REPORT" 2>&1; then
  tail -n 20 "$REPORT" | sed 's/^/    /'
  stop "datagen's tests fail; publishing nothing. The whole run is in $REPORT"
fi
rm -f "$REPORT"

LAST="$("$PYTHON" -c '
import json
from datagen.paths import DATASETS_DIR
print(json.load(open(DATASETS_DIR / "catalog.json"))["datasets"][0]["coverage"]["last_day"])
')"

git add -- "${PUBLISHED[@]}"
git commit --quiet --message "chore: data sync through $LAST" \
  --message "Written by ops/sync.sh on a schedule. It touches the datasets and
the page that states them, and nothing else." \
  || stop "nothing staged after all"

git push --quiet origin "HEAD:$PUBLISH" || stop "the commit is made but the push failed"
say "published $(git rev-parse --short HEAD): data through $LAST"
}
exit
