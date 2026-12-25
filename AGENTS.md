# Working in this repository

Read `GUIDELINES.md` before adding code or data. It decides the two questions
that are easy to get wrong here: which layer a thing belongs to, and whether
its output may be committed. `README.md` describes the project itself.

## What is likely to trip you up

- **`datagen` is the only writer of `datasets/`.** Do not edit those files, and
  do not add a fourth one by hand. A computation that needs Python *and* has to
  appear on the dashboard becomes a dataset there, with the tests that implies.
  A computation that answers one article's question does not: it belongs to
  that article, in its own `analysis.py`.
- **Three committed files are written by something else.** An article's page is
  generated into its folder and `sitemap.xml` is written beside it, both by
  `publish/`; `viewer/catalog.html` is written by `datagen` from the catalogue
  beside the data, on every run. None of the three is edited by hand: a test
  regenerates each and fails on the first differing byte, and the hourly sync
  publishes the catalogue page with the data it describes.
- **Derived data is never committed. Documents are.** Not a CSV, not a cache,
  not a copy for convenience -- a tool computes what it draws, every time it
  draws it. But a page that states something rather than answering a question
  the reader is still forming is a document: it is generated offline, committed
  and held to its sources by a test. An article's `results.json` is the oldest
  case; its page and the catalogue's are the same bargain. `GUIDELINES.md`
  draws the line, and `## Articles` below says what it costs.
- **The viewer has no build step.** Plain ES modules, so the same file runs in
  the browser and under `node --test`. Nothing to install, nothing to compile,
  no bundler to add.
- **The sync pauses on purpose.** `python -m datagen` stops when the drive gets
  warm and continues when it cools. A pause is not a hang; wait.
- **A draft article's `archive/` holds code that does not run.** The old
  explorations were moved into drafts as they were, and most of them want a
  feature computation that was deleted when features moved to the browser.
  Reviving one is a job, not an oversight: each draft's `QUESTION.md` says what
  it would take and in what order.
- **The crawler's tests need a block file** of about 130 MB that is not in the
  repository. Without it `make test` fails on a missing file.

## Articles

An article asks one question, answers it offline, and publishes the evidence
beside its text. This is the main line of the project, so most of what follows
is a rule rather than a convention.

**The folder.** Each article lives in `articles/<slug>/`: its text in
`article.md`, its question in `QUESTION.md`, its `analysis.py`, its pinned
`requirements.txt`, and the `results.json` the analysis wrote. Text and
analysis stay together because they are one claim. The results are committed
with the article and record the dataset commit, the last day used, and the
Python and library versions they were produced with. A folder whose name starts
with `_` is not an article -- `articles/_template/` is the template -- and every
listing and every test skips those.

**Everything that tells a story is an article.** A trial, a strategy, a
statistical question: each reads the datasets, transforms them, and produces
data that answers something. There is no separate home for any of them.

**Draft or published.** The status sits in the header of `article.md`. The site
lists only published articles; drafts stay visible in the public repository,
which is the reason for keeping them there. A draft may be incomplete, or not
runnable at all. Publishing requires the full shape: a standalone `analysis.py`
that runs at a pinned commit, a `results.json`, and passing tests.

**Who wrote it, and who accepted it.** Two header lines. `written:` names what
made the article; `reviewed:` names who read it and accepted it for
publication, which is all that word is taken to mean here -- not that the
statistics were re-derived by a second party. A published article says both. A
draft has not been accepted by anybody, so it says only who wrote it, and
saying otherwise would undo the one thing the header is for.

Both are free text: a model, a person, several, or just "human". A fixed
vocabulary would have to be guessed at now and be wrong later -- "ai-written"
will not say what wrote it in a year -- and an article is frozen once
published, so a header it does not carry at publication is one it can never
carry.

An inconclusive exploration can still be published. "We looked and found
nothing" is a story, and so is an article about articles.

**An article that measures nothing is the one exception to that shape.** A page
explaining how the site works states no figure of its own, so it has no
analysis to pin, no results to commit, and no question note -- `QUESTION.md`
presupposes an analysis it does not have. It is published on its text and its
passing tests alone.

The exemption is exactly that narrow, and the test of it is the prose, not the
subject: an article that states one measured figure has an analysis that
produced it, whatever else the article is about. An explanation that wants to
quote a number is not exempt, it is an article with an analysis. If it draws a
chart of the datasets it still names the commit it was written against, because
the link under that chart pins to it.

**Published articles are frozen.** One answers its question at a moment, at a
pinned dataset commit. Asking the same question later with more data is a new
article that links to the old one, never an edit of it. Old articles are never
edited by search and replace, and after publication a result changes only with
a dated correction note in the article.

A result that has to be current every day is not an article. It is promoted
into `datagen` and becomes a published dataset: the route a strategy takes is
draft article, published article, dataset.

**Reuse is by copying.** When one article uses another's method, the method is
copied in with a version marker, the way the template's loader block is.
Improving a method never changes an article that was already published.

**The analysis is standalone.** `analysis.py` is the only writer of its
article's results. It imports the standard library and its pinned packages and
never project code, so an article published today still runs when the viewer
has moved on.

**Statistics come from established, pinned libraries** -- numpy, scipy,
statsmodels, scikit-learn and similar -- never from hand-written code. A
library a new article needs goes into that article's `requirements.txt` and is
named in the hand-over. Hand-written statistics in a migrated draft are listed,
not quietly rewritten.

**Only that article's page reads its results.** No other page, chart or script
may depend on them. Every number in an article's text comes from them, and a
test checks it.

## Commands

```bash
python -m pytest datagen -q                    # 753 tests, warnings are errors
python -m pytest articles -q                   # reruns each analysis; needs the network
cd viewer && node --test tests/                # 275 tests, no dependencies
bash testkit/run_all.sh crawler/build/crawl    # offline, synthetic, end to end
python3 testkit/serve.py                       # then /viewer/, from this directory
```

## How changes land

One functionality per commit. Write the code and its tests, run everything
above that your change can affect, then stop and hand over the change with a
commit message -- the maintainer reviews, commits and pushes. Do not commit or
push.

If a step fails, report the failure and stop. Do not work around it.

**Work happens on `dev`.** `main` is what the world reads, and a phase lands on
it as a pull request when the phase is finished -- or as more than one, when a
later row cannot be done until an earlier one is live and the world is reading
it. So a change is made on `dev` and nowhere else, and a published article, a
dataset URL or a figure that somebody has cited is a thing on `main` -- which
is why the freeze above is a rule and not a habit.

**One thing writes to `main` by itself**, and it is not a person and not you:
`ops/sync.sh` runs hourly from a checkout of its own and publishes `datasets/`.
It touches no other path. So `main` moves under `dev` all the time, and `dev`
takes those commits in often enough that a phase's pull request is about the
phase and not about a month of data:

```bash
git merge origin/main              # during the work; dev keeps its own commits
git merge --ff-only origin/main    # after a pull request lands; dev is level again
```

Merged, never rebased, and `dev` is never deleted and recreated. A rebase
rewrites commits that are already pushed; a squash merge does the same from the
other end, and either one stops `dev` being an ancestor of `main`, after which
every catch-up replays changes that are already there. Only `datasets/catalog.json`
can conflict, because it is the one file both the sync and a code commit write;
`ops/README.md` says how to resolve it, which is never by hand.

**A merge that moves `datasets/` leaves `viewer/catalog.html` describing data
that has gone.** The page and the data are one statement and git merges them as
two files, so nothing conflicts and nothing asks. Run `python -m datagen.catalog_page`
after such a merge, in either direction; a test fails until you do, and
`ops/README.md` says what it cost the first time.

Nothing else about that job is your concern unless it has failed; `ops/README.md`
says where its log is.
