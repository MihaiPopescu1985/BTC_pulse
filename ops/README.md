# ops

Tooling that runs unattended. Not a layer: nothing in the project imports it,
and it computes nothing that any page or article reads.

There is one thing here, and it is the only part of this repository that
commits and pushes by itself, so it is worth saying plainly what it will and
will not do.

## `sync.sh` — the hourly data sync

Brings the datasets up to date and publishes them on `main`.

**It publishes `datasets/` and nothing else.** If any other path in its tree
has changed, the run stops. The commit it writes stages `datasets` by pathspec
rather than staging everything, so a stray file cannot ride along even if the
check were wrong.

**It runs in a checkout of its own, on a branch of its own.** A parse takes
hours and the job fires hourly, so it cannot share a working tree with anybody:
a job that checks out a branch in a tree somebody is editing will eventually
stash work mid-edit.

The branch matters as much as the tree. A branch can be checked out in one
worktree only, so a sync tree standing on `main` locks the name out of the
clone where the work happens -- no `git checkout main`, no `git fetch . dev:main`,
and no merging into it. The job never wanted the branch, only the content and
the right to publish, so it stands on `sync`, a mirror it resets to
`origin/main` each run, and pushes `HEAD:main`. `main` is then free everywhere
and is only ever written by a push: hourly by this job, and by a pull request
when a phase lands.

**One at a time.** `flock -n` means a tick that finds a run in progress exits
immediately and reports that it did nothing. Most hourly ticks do exactly that,
and that is the design rather than a fault. A run that wedges is killed after
twenty hours, because a lock held for ever would silently stop the sync.

**It stops rather than guesses.** Not on `main`, a drive unmounted, `main`
diverged from the remote, the datasets failing their own tests: each ends the
run with a line in the log saying which, and publishes nothing. The one case it
cannot make safe is a push that fails after the commit is made -- the next run
fast-forwards and pushes both.

**The datasets are tested before they are published**, not after a reader finds
the problem. `pytest datagen` costs seconds against a parse of hours.

### Setting it up

`datagen` is installed editable, so **the interpreter decides which checkout
gets written**, not the directory the script runs in. A sync tree using the
main clone's venv would publish into the main clone and commit nothing. The
sync tree therefore needs a venv of its own, installed from its own `datagen`:

```bash
git worktree add /mnt/data/mihai/BTC_pulse-sync main
cd /mnt/data/mihai/BTC_pulse-sync
python3 -m venv .venv
.venv/bin/pip install -q -r datagen/requirements.txt
.venv/bin/pip install -q -e datagen
```

The script checks this before it does anything, and says which checkout the
venv writes to if it is the wrong one.

Put the tree on the same filesystem as the data, not under `/home`: the venv
alone is 200 MB, and here `/` had 6 GB left where `/mnt/data` had 214. A
worktree cannot be moved across filesystems afterwards -- `git worktree move`
refuses with "Invalid cross-device link" -- so it has to be removed and added
again, venv and all.

Pushing needs credentials that work **with no terminal and no session
attached**. An SSH key has none to expire, and no passphrase, because nothing
will be there to type one:

```bash
ssh-keygen -t ed25519 -C btc-pulse-sync -f ~/.ssh/btc_pulse_sync
# add ~/.ssh/btc_pulse_sync.pub to GitHub as a deploy key with write access
git -C /mnt/data/mihai/BTC_pulse-sync remote set-url origin git@github.com:MihaiPopescu1985/BTC_pulse.git
```

Then, hourly:

```cron
17 * * * * BTC_PULSE_SSH_KEY=/home/mihai/.ssh/btc_pulse_sync /mnt/data/mihai/Documents/BTC_pulse/ops/sync.sh /mnt/data/mihai/BTC_pulse-sync
```

The key is named because **cron has no ssh-agent**. A desktop session can push
with a key a keyring is holding and a name ssh would never try on its own; cron
has neither, and fails with `Permission denied (publickey)`. Naming it in
`~/.ssh/config` under `Host github.com` works equally well -- the point is that
something must name it, and the job should not depend on who is logged in.

Seventeen past rather than on the hour: nothing else here cares, and a job that
starts when every other cron on the machine starts is a job that competes for
the same disk.

That path is the **work** clone, on `dev`. Once `ops/` is on `main`, prefer the
sync tree's own copy -- `/mnt/data/mihai/BTC_pulse-sync/ops/sync.sh` -- so the
script and the branch it publishes travel together, rather than cron running a
file on the branch somebody is editing.

Which is safe only because of the brace around this script's body, and that is
worth knowing before anybody removes it. The sync fast-forwards its checkout,
and `git` rewrites a file **in place, keeping the inode** -- measured, not
assumed. Bash reads a script in pieces as it runs, so a file replaced that way
underneath it resumes at a byte offset into the new version: half of one
script and half of another. Measured too, with a script that appended a line
to itself and then executed the line, which had not existed when it started.
Wrapping the body in a compound command makes the parser take all of it before
the first line runs, and the same test then showed the appended line reaching
the file and never running. Tools that replace by rename -- `sed -i`, for one
-- cannot do this, which is why it is easy to believe the problem is
theoretical.

The log is `~/.local/state/btc-pulse-sync.log` unless a second argument says
otherwise. Cron sends no mail, so the log is where a failed run is found.

### What it does not do

It resets `sync` to `origin/main` rather than merging, because `sync` is a
mirror and not a place work happens -- which also takes in whatever a pull
request merged since the last run, with no special case. A commit it made but
could not push is sent again before the reset, so a failing push is noticed
rather than quietly discarded hour after hour.

It does not merge, branch or touch `dev`. It does not run the crawler. It does
not edit an article or a page. If the datasets need a change that is not a
sync, a person makes it on `dev` like any other change.

## When `datasets/catalog.json` conflicts

One file in `datasets/` has two writers, and it is worth knowing which before a
merge surprises somebody. The three `daily_*.json` are written only by this
job. The schemas under `datasets/schema/` are written only by a code commit.
`catalog.json` is written by both: this job rewrites it every hour because the
coverage moved, and a change to `datagen/src/catalog.py` rewrites it because
the descriptions did.

So a pull request that touched the catalogue can conflict there, and only
there. Never hand-merge it. It is generated, so:

```bash
git checkout --theirs -- datasets/daily_amounts.json datasets/daily_tx_size.json datasets/daily_price.json
python -m datagen datasets
git add datasets
```

Take the data from `main`, which owns it, then regenerate the catalogue from
that data and the merged code. The result is what the next sync would have
written anyway.
