# ops

Tooling that runs unattended. Not a layer: nothing in the project imports it,
and it computes nothing that any page or article reads.

There is one thing here, and it is the only part of this repository that
commits and pushes by itself, so it is worth saying plainly what it will and
will not do.

## `sync.sh` — the hourly data sync

Brings the datasets up to date and publishes them on `main`.

**It publishes the datasets and the page that states them, and nothing else.**
That is `datasets/` and `viewer/catalog.html`, which `datagen` writes from the
catalogue it has just written: the page describes a coverage that moves every
hour, so publishing the data without it would leave the site describing data
that is no longer there. If any other path in its tree has changed, the run
stops. One list in the script names what may be published, and both the guard
and the commit read it; the commit stages those paths by pathspec rather than
staging everything, so a stray file cannot ride along even if the check were
wrong.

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

**Its lock can be borrowed.** Work by hand that must not meet a sync, because
both use the databases, runs under the same lock. The ticks then do nothing
until it is done, and the next one after that is an ordinary sync:

```bash
flock -n /tmp/btc-pulse-sync.lock <command>
```

That is the path under cron, which sets no `XDG_RUNTIME_DIR`. If a sync is
running the command does not start, and can be tried again in a minute.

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

The databases are where `datagen/src/paths.py` says, `/media/mihai/BTC/databases`,
with the crawler beside them. The ones in `/media/mihai/BTC/db` have an earlier
layout, which today's code refuses and the code before the switch needs. So
going back is reverting the pull request that made the switch, and nothing
else: the folder comes back with the code, and the next run catches it up.

Then, hourly:

```bash
install -m 755 ops/launcher.sh ~/.local/bin/btc-pulse-sync
```

```cron
59 * * * * /home/mihai/.local/bin/btc-pulse-sync
```

**Cron runs the launcher, never this script directly**, and the copy it runs
sits outside every working tree. `ops/launcher.sh` says why in full; the short
version is that `ops/sync.sh` lives in a checkout people work in, so a merge or
a reset can replace it under the job -- which happened twice on 2026-12-20, the
second time costing four hours -- and that a script too damaged to parse is
also too damaged to reach its own logging, so the failure is silent. The
launcher opens the log before anything can fail, refuses a script that does not
parse, and records which. It also runs the script through `bash` rather than
executing it, so a lost execute bit is one fewer way to break the job.

It takes the paths and the key from its own defaults, which is why the cron
line no longer carries them, and passes arguments through: `btc-pulse-sync
--check` walks the whole chain and prints to the terminal instead of the log.

**Reinstall it when `ops/launcher.sh` changes.** Nothing does that for you, and
nothing should -- a job that updates itself from a checkout is the failure the
launcher exists to prevent. It is built to change almost never.

The temporary directory is named for the same kind of reason: **cron has no
`TMPDIR`**, so without one everything a run makes lands in `/tmp`, and here `/`
is a 34 GB partition that is normally two thirds full. On 2026-12-27 that
stopped the sync for an hour: `pytest datagen` builds its fixtures under
`TMPDIR`, `datagen` keeps 20 GB free on the drive it writes databases to, and
eight tests that parse nothing real failed reporting a disk none of them
touches. The run read that as "the datasets are bad" and published nothing.
Anyone running the job by hand has a `TMPDIR` already and sees none of it,
which is the worst way round for a fault to sit.

The key is named because **cron has no ssh-agent**. A desktop session can push
with a key a keyring is holding and a name ssh would never try on its own; cron
has neither, and fails with `Permission denied (publickey)`. Naming it in
`~/.ssh/config` under `Host github.com` works equally well -- the point is that
something must name it, and the job should not depend on who is logged in.

One to the hour rather than on it: a parse of a day already parsed takes about
a minute, so the commit lands around `:00`, and a job that starts when every
other cron on the machine starts is a job that competes for the same disk.

The launcher still points at the work clone's `ops/sync.sh`, which is a
deliberate choice over the two alternatives. The sync tree's own copy would be
governed by `main` and untouchable by development, but then a bad commit on
`main` breaks the job with no way to repair it except another push -- and
`main` has demonstrated it can carry a broken script. A second frozen copy of
the script would drift from the repository in silence. Pointing at the work
clone keeps one script, repairable in place, and moves the thing that must not
break -- the reporting -- out of its reach.

A script read from a checkout is safe only because of the brace around this script's body, and that is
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

The log is `~/.local/state/btc-pulse-sync.log` unless an argument says
otherwise. Cron sends no mail, so the log is where a failed run is found -- and
every run now opens with the launcher's `cron fired`, written before any test
can fail. **The absence of that line is the signal that cron did not fire at
all**, which nothing could distinguish before: a job that never started and a
job that died before reaching its logging left exactly the same empty log.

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
merge surprises somebody. The `daily_*.json` are written only by this
job. The schemas under `datasets/schema/` are written only by a code commit.
`catalog.json` is written by both: this job rewrites it every hour because the
coverage moved, and a change to `datagen/src/catalog.py` rewrites it because
the descriptions did.

So a pull request that touched the catalogue can conflict there, and only
there. Never hand-merge it. It is generated, so:

```bash
git checkout --theirs -- datasets/daily_amounts.json datasets/daily_tx_size.json datasets/daily_fees.json datasets/daily_coins.json datasets/daily_addresses.json datasets/daily_price.json datasets/daily_range_forecast.json datasets/daily_range_forecast_2.json
python -m datagen.catalog
python -m datagen.catalog_page
git add datasets viewer/catalog.html
```

Take the data from `main`, which owns it, then rebuild the description from
that data and the merged code.

**Not `python -m datagen datasets`**, which this said until 2026-12-24 and
which undoes the line above it: that command rebuilds the datasets from
*this* checkout's databases and from Binance, so a work clone a parse behind
the sync publishes data older than `main`'s and the merge commits the
regression. It also stamps `generated` from its own clock, which is the truth
for a sync and a lie here -- the data was written by the sync this merge took
it from, and `python -m datagen.catalog` carries that sync's time forward
rather than claiming one of its own.

That stamp is why the step is worth doing even when nothing looks wrong. On
2026-12-24 it was skipped, every test passed, and the dashboard told every
reader "synced 18h ago" over data written an hour earlier. Nothing could
catch it: the catalogue is the only thing in the tree that knows when the
datasets were written, so there is nothing to check it against. The one
trace was `datasets/schema/*.json` still carrying the previous day's mtime,
because a real run rewrites those too.

## The file that cannot conflict, which is worse

`viewer/catalog.html` and the data it describes are one statement, written by
one run. Git merges them as two files. Nothing conflicts, so nothing asks: a
branch that generated the page while its `datasets/` were behind `main` merges
cleanly into a tree where the page states one coverage and the data states
another, and both sides look like the change their author meant.

Measured on 2026-12-22, at the first merge after the page existed. `main` had
moved 47 sync commits under `dev`; the merge kept dev's page and main's data,
exactly as asked, and the published page said **6,556 days, to 2026-12-20**
beside data that ran to **6,558 days and 2026-12-22**. Nothing was wrong with
the generator -- it had written the page correctly, from the catalogue as it
stood on the branch where it ran.

This job repairs it on its next completed run, since it regenerates the page
from the catalogue it has just written. But a run can be hours, and "right
again within a few hours" is not the promise the page makes.

So after any merge that moves `datasets/`, in either direction:

```bash
python -m datagen.catalog_page
```

`viewer/tests/catalog.test.js` fails until that is run, which is how the skew
above was found rather than noticed.
