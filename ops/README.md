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
@@ -109,6 +117,34 @@ otherwise. Cron sends no mail, so the log is where a failed run is found.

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
