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
BRANCH="sync"
# A wedged run must not hold the lock for ever, or every later tick is a
# no-op and the sync quietly stops. Long enough for a full parse from cold.
DEADLINE="20h"
@@ -82,7 +90,7 @@ ROOT="$("$PYTHON" -c 'from datagen.paths import REPO_ROOT; print(REPO_ROOT)')"
[ "$ROOT" = "$WORKTREE" ] || stop "this venv writes to $ROOT, not $WORKTREE"

HERE="$(git rev-parse --abbrev-ref HEAD)"
[ "$HERE" = "$BRANCH" ] || stop "on $HERE, not $BRANCH -- see ops/README.md"

# The drives the parse reads. Unmounted, datagen would either fail halfway or
# find nothing to do and report success; neither is worth a commit.
@@ -98,18 +106,32 @@ STRAY="$(git status --porcelain -- . ':(exclude)datasets' | head -5)"
[ -z "$STRAY" ] || stop "the tree has changes outside datasets/:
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
@@ -148,7 +170,7 @@ git commit --quiet --message "chore: data sync through $LAST" \
--message "Written by ops/sync.sh on a schedule. Only datasets/ is touched." \
|| stop "nothing staged after all"

git push --quiet origin "HEAD:$PUBLISH" || stop "the commit is made but the push failed"
say "published $(git rev-parse --short HEAD): data through $LAST"
}
exit
