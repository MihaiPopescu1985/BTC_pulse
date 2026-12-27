#!/bin/sh
# What cron runs. It is installed outside every git working tree, and it is the
# only thing in this job that cron knows about.
#
# The sync script itself lives in a checkout that people work in, so a merge, a
# reset or a branch switch can replace it under the job. That happened twice on
# 2026-12-20 -- once from a merge that committed a diff in place of the file,
# once from a hard reset that discarded the repair -- and the second time cost
# four hours of sync.
#
# What made those four hours invisible is the part worth fixing. `say` and the
# redirect that points it at the log are both defined inside sync.sh, below the
# line a damaged file stops parsing on. A script too broken to run was also too
# broken to report that it had not run, and cron sends no mail, so nothing
# anywhere recorded the failure.
#
# So this file does three things and nothing else: it opens the log before
# anything can fail, it refuses to run a script that does not parse, and it
# writes down which of those happened. It is deliberately dull and it changes
# almost never -- that is the whole of why it can be trusted to report on
# something that does.
#
#   install -m 755 ops/launcher.sh ~/.local/bin/btc-pulse-sync
#   59 * * * * /home/mihai/.local/bin/btc-pulse-sync
#
# Given arguments it passes them through and prints to the terminal instead of
# the log, so `btc-pulse-sync --check` exercises this whole chain by hand --
# the same path cron takes, which is the only kind of check worth having.
#
# Reinstall it when this file changes. Nothing does that automatically, and
# nothing should: a job that updates itself from a checkout is the failure this
# file exists to stop.

set -eu

SCRIPT="${BTC_PULSE_SCRIPT:-/mnt/data/mihai/Documents/BTC_pulse/ops/sync.sh}"
WORKTREE="${BTC_PULSE_WORKTREE:-/mnt/data/mihai/BTC_pulse-sync}"
LOG="${BTC_PULSE_LOG:-${XDG_STATE_HOME:-$HOME/.local/state}/btc-pulse-sync.log}"
: "${BTC_PULSE_SSH_KEY:=$HOME/.ssh/btc_pulse_sync}"
export BTC_PULSE_SSH_KEY

# Temporary files go on the drive that has room, not on the root filesystem.
# Cron sets no TMPDIR, so everything the run makes -- pytest's trees above
# all -- lands in /tmp, and here / is a 34 GB partition that is normally two
# thirds full. A person running this by hand has a TMPDIR already and never
# sees it; cron does, which is the worst way round. It is set here rather
# than in sync.sh because it is a fact about this machine, and this file is
# the one that already holds those.
: "${BTC_PULSE_TMPDIR:=/mnt/data/mihai/tmp}"
if mkdir -p "$BTC_PULSE_TMPDIR" 2>/dev/null; then
  TMPDIR="$BTC_PULSE_TMPDIR"
  export TMPDIR
fi

# Cron's run is the silent one, so it is the one that goes to the log. A run
# with arguments is a person watching, and talks to them.
if [ "$#" -eq 0 ]; then
  mkdir -p "$(dirname "$LOG")"
  exec >>"$LOG" 2>&1
fi

say() { printf '%s  launcher: %s\n' "$(date -Is)" "$*"; }

# First line of every run, before any test can fail. Its absence is now the
# signal that cron did not fire at all, which nothing could tell us before.
say "cron fired"

[ -f "$SCRIPT" ] || { say "STOP: $SCRIPT is missing"; exit 1; }

# The check that would have caught both of this morning's failures, and the
# reason this file runs bash rather than exec'ing the script: a lost execute
# bit is one more way the checkout can break the job, and going through bash
# removes it.
if ! bash -n "$SCRIPT" 2>/dev/null; then
  say "STOP: $SCRIPT does not parse, so it was not run. bash says:"
  bash -n "$SCRIPT" 2>&1 | sed 's/^/                             /'
  exit 1
fi

exec bash "$SCRIPT" "$@" "$WORKTREE" "$LOG"
