# Working in this repository

Read `GUIDELINES.md` before adding code or data. It decides the two questions
that are easy to get wrong here: which layer a thing belongs to, and whether
its output may be committed. `README.md` describes the project itself.

## What is likely to trip you up

- **`datagen` is the only writer of `datasets/`.** Do not edit those files, and
  do not add a fourth one by hand. A computation that needs Python *and* has to
  appear in a chart becomes a dataset there, with the tests that implies.
- **Derived data is never committed.** Not a CSV, not a cache, not a copy for
  convenience. The viewer computes what it draws, every time it draws it.
- **The viewer has no build step.** Plain ES modules, so the same file runs in
  the browser and under `node --test`. Nothing to install, nothing to compile,
  no bundler to add.
- **The sync pauses on purpose.** `python -m datagen` stops when the drive gets
  warm and continues when it cools. A pause is not a hang; wait.
- **`trials/` does not import successfully.** It refers to modules that were
  deleted when the feature computation moved to the browser, and to `sklearn`,
  which is no longer a dependency. That is a known state, not a bug to fix in
  passing.
- **The crawler's tests need a block file** of about 130 MB that is not in the
  repository. Without it `make test` fails on a missing file.

## Commands

```bash
python -m pytest datagen -q                    # 623 tests, warnings are errors
cd viewer && node --test tests/                # 79 tests, no dependencies
bash testkit/run_all.sh crawler/build/crawl    # offline, synthetic, end to end
python3 testkit/serve.py                       # then /viewer/, from this directory
```

## How changes land

One functionality per commit. Write the code and its tests, run everything
above that your change can affect, then stop and hand over the change with a
commit message -- the maintainer reviews, commits and pushes. Do not commit or
push.

If a step fails, report the failure and stop. Do not work around it.
