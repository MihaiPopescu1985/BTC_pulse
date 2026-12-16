# Guidelines

What this file decides: where new code goes, and where new data goes. It does
not describe the project -- `README.md` does that, and each subproject's README
describes itself.

## The layers, and the one direction

| | Language | Reads | Writes |
|---|---|---|---|
| `crawler/` | C | `blk*.dat` | text |
| `datagen/` | Python | that text | the databases, and the published datasets |
| `articles/` | Python, Markdown | `datasets/`, at a pinned commit | one question's answer: text and `results.json` |
| `viewer/` | JavaScript | `datasets/`, `articles/` | charts, in the browser |

Each layer reads from the one above it and never back up. `crawler` does not
know what consumes its output; `datagen` does not know what a chart looks like.
A layer that needs something from below it is a layer in the wrong order.

What separates the layers is when the code runs and what it is answerable for,
rather than which language it is written in. Offline code produces the
evidence; the viewer reads files and draws them, and never computes a claim.

`articles/` is where every story lives, whatever it is about: a trial, a
strategy, a statistical question. Each of those reads the datasets, transforms
them and produces data that answers something, which is one shape and wants one
home. `AGENTS.md` carries the rules an article follows.

`extension/` (Simple Runner) and `testkit/` are tooling, not layers. Nothing in
the chain depends on them.

## One published boundary

`datasets/` is the only data in the repository. It holds raw data at the finest
granularity the chain gives, it is committed, and `datagen` is the only thing
that writes it. Everything else consumes it.

It is committed on purpose: GitHub Pages serves the repository, so a dataset
that is not committed is a chart that does not load. Do not gitignore it.

**Data derived from it is personal.** A layer may transform the datasets and
produce new data, but that data is not shared and not committed -- not even when
two applications compute something similar, or identical. Two layers each doing
the same arithmetic is cheaper than one derived file that both depend on,
because a derived file goes stale silently and nothing tells you. The charts in
this repository were once months behind the data for exactly that reason: they
read a committed copy, and the copy was refreshed by hand.

So: published raw data, or nothing -- with one exception, added on 2026-12-15.

**An article's results are committed with the article.** An article asks one
question and answers it in Python, with numpy, scipy and statsmodels, in a
standalone `analysis.py` beside its text; the `results.json` it writes is
committed. The reason the general rule does not reach it: a published article
is a claim about a particular day's data and does not change when the data
does, so a result that goes stale is the point rather than the hazard. What
makes it safe is that it is owned. One article's results are written by that
article's script, read by that article's page, and depended on by nothing else
-- so there is no second consumer to drift away from, which is what the general
rule exists to prevent. `AGENTS.md` carries the conditions in full.

## Python writes files, JavaScript writes pixels

That is what it comes to in practice, and it falls on the publishing boundary
rather than on taste. Python when the output is a published dataset or a piece of knowledge.
JavaScript when the output is something to look at.

Performance is not part of this decision and should not be argued from. The
datasets are 1.75 MB and at most 6548 rows; the full feature set takes 113 ms in
pandas and 48 ms in JavaScript. Either language is instant here. What separates
them is that Pages serves static files, so anything Python computes has to
become a committed file to be seen, and anything JavaScript computes does not.

## The escape hatch, and its price

If a computation genuinely needs Python *and* has to appear in a chart, there
are two routes and no third. It goes into `datagen` and becomes a published
dataset, with the validation and the tests that implies -- or, when it answers
one article's question and nothing else's, it stays in that article's own
`analysis.py` and its results are committed beside the text.

Which one applies is decided by who reads the output. A number the dashboard
draws, or that a second article would want, is a dataset. A number that only
one article's page will ever show is that article's own.

The price is deliberate either way. What it buys is that no file is written by
one thing and read by another without being published.

## One viewer, no build step

The same files are served locally and by Pages -- a plain static server and a
static host take the identical code path. No bundler, no transpiler, no
generated site directory.

Charts are ECharts, loaded at a pinned version. Vendor the library rather than
depending on a CDN staying up.

Write plain ES modules, so the same file runs in a browser and under
`node --test` without a build.

## Tests

`datagen` runs under pytest with `filterwarnings = ["error"]`: this layer is the
standard library plus `requests` and `pandas`, so an unexpected warning is a
real signal rather than third-party noise.

`viewer` runs under `node --test`, with no dependencies.

`articles` runs under pytest too, and reruns each analysis against its
committed results. Warnings are not errors there: the layer depends on numpy,
scipy and statsmodels, whose warnings are mostly about their own future and
arrive on a schedule nobody here sets.

A new transformation lands with a test. A fix for something nobody noticed lands
with the test that would have noticed.

## Writing code here

A file explains only itself. Its docstring states what it is for; the reasoning
behind a decision goes in the subproject's README. No subproject holds details
about another, in code or in prose, except where it actually uses something from
it.

New code does not cite what it replaced. Keep the reason, drop the pointer: a
comment that says *why* a thing is done this way is worth having, and the name
of the file that used to do it is not.

Comment the surprises, not the syntax. "Why" in code belongs to the cases where
it prevents a specific wrong edit.

One functionality per commit.
