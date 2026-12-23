# publish

Turns documents into the form they are published in. Three programs:

| | writes | from |
|---|---|---|
| `articles.mjs` | `articles/<slug>/index.html` | `article.md` and the `results.json` beside it |
| `sitemap.mjs` | `sitemap.xml` | `articles/index.json`, and the pages that are documents |
| `huggingface.mjs` | `build/huggingface/`, committed nowhere | `datasets/`, at a named commit |

The first two write files this repository keeps. The third writes a folder for
somebody to upload by hand, and `## A copy on another host` says why that is a
different kind of job.

## Why there is a program here at all

`GUIDELINES.md` draws the line this folder sits on. Derived *data* is never
committed, because a stale number misleads a reader. A *document* is the other
case: it states something rather than answering a question the reader is still
forming, it is read far more often than it changes, and it has to be legible to
a reader that executes nothing -- which is most of what reads the web now, and
nearly all of what reads it on an agent's behalf. So a document is generated
offline, committed, and held to its sources by a test.

That bargain is only safe with one writer and one test. This folder is the
writer; `viewer/tests/published-pages.test.js` and `viewer/tests/sitemap.test.js`
are the tests. Each regenerates what its program writes and fails on the first
byte that differs, so a page cannot quietly stop being the article it was made
from and the sitemap cannot come to name a page that is not there. The fix when
one fails is never to edit the file it names:

```sh
node publish/articles.mjs
node publish/sitemap.mjs
```

## Why it is not in `viewer/`

The viewer has no build step, and nothing here is one: no file the viewer
serves is compiled, bundled or installed, and every module in it still runs in
the browser exactly as it is written. What these programs do is import those
same modules and ask them for an article's markup, or for an article's address,
without a browser attached. Putting them inside `viewer/` would have invited
the opposite reading.

## Why it imports the viewer's modules instead of having its own

So that there is nothing to keep in step. Every sentence on a generated page --
the byline, the provenance line, each figure's caption, the prose itself -- is
composed by the module that composes it for the browser. A second
implementation here would be a second thing to be wrong, and the kind of wrong
that no test of either half would catch.

The sitemap imports the same modules for the same reason, though what it takes
from them is shorter: `readIndex` for which articles are published and in what
order, and `articleUrl` for where one is. An address typed here would be free
to stay right while the site moved, which is the one failure a sitemap is worst
at having -- a dead link handed to a reader who will not look twice.

## Why the data is pinned, and where it comes from

An article is frozen at a dataset commit, and its captions name a date range.
Drawn from the data as it stands, a caption would stop being true within the
hour and the test above would fail every time the sync ran. So the figures are
built from the datasets **as they stood at the article's own commit**, read out
of this repository's history with `git show` rather than fetched -- the commit
is already here, and a generator that needs the network is a generator that
stops working on a train.

The clock is pinned too, to that commit's own date. The page has to drop the
day that was still being written when the snapshot was taken, which is the day
the author's browser dropped; a clock reading "now" would silently add a day to
the page every time it was generated, and nothing would be able to tell that
from a real change.

## Which pages the sitemap names, and which it leaves out

A sitemap is a claim about which URLs are pages, and on this site that is not
the same as which URLs exist. Most of what the viewer serves is a program:
fetched without a script run, the dashboard reads "Price — Transactions —
On-chain amount —" with every figure a dash, because a script fills them. Phase
11 measured the same thing on the article shell -- 18 words against 2,450 at
the folder the article is published in -- and the lesson transfers: asking a
crawler to index a page about nothing is how a site comes to be judged by its
emptiest page.

So what is listed is what says what it says on its own: the front door, the
catalogue, `llms.txt`, and each published article. Nothing is hidden by the
omission. The front door links the dashboard, the listing and the explorer in
its markup, and a sitemap is a hint about what to index rather than a gate on
what may be crawled.

A test draws that line as a number, between the dashboard's 254 words and the
front door's 354, so adding a page to the sitemap means first making it say
something.

## Why only the articles carry a date

`lastmod` is on the published articles and on nothing else, which is narrower
than it was planned to be. Two things only became visible once the file had to
be committed and tested.

A date read from git cannot be held by a test. The generator runs before the
commit it is part of, so for a file that same commit changes it can only record
the date of the **previous** commit that touched it. Once the commit lands,
regenerating gives a different date and the test fails -- so every change to a
listed page would need a second commit to settle it.

A date read from the data cannot be held either, at least for the catalogue:
`viewer/catalog.html` is rewritten and committed by the hourly sync, so no date
put here survives the hour, whatever it was read from.

An article's day is neither of those. It is already written down in
`articles/index.json`, where a test checks it; it is the day the article was
published rather than the day its markup was last generated, so regenerating
the page does not move it; and a published article is frozen. It is the one
date on this site that is a fact about the page rather than about the last time
somebody ran something.

Everything else says nothing, which is the honest answer and not a gap: a search
engine uses `lastmod` only where it is consistently accurate and ignores the
element otherwise, so a date that is nearly right costs the dates that are.
`changefreq` and `priority` are absent for a plainer reason -- the engines that
read this ignore both, and nothing here could derive them, so they would be the
only typed claims in the file.

## What an article's page says to a machine

`articles.mjs` writes one schema.org block into each published article's page,
built by `structured-data.mjs` from the article's own header. A `WebPage` whose
`mainEntity` is the `Article`, because that is where schema.org puts the two
lines this is mostly for: `reviewedBy` belongs to a page, which is the thing
somebody checked, and `author` to the work, which is the thing somebody wrote.

Drafts carry none. A draft is in no sitemap and linked from nowhere, and
structured data is a publication signal: a draft carrying it would be
announcing itself as the thing its own header says it is not. The generator
refuses one rather than skipping it quietly.

### Why the author is plain text

`"author": "Claude Opus 5"`, and not `{"@type": "Person", "name": ...}`.

`written:` is free text on purpose. `AGENTS.md` says why: a fixed vocabulary
for what made an article would have to be guessed at now and be wrong later,
and the honest values include a model, a person, several, and "human".
schema.org's `author` expects a Person or an Organization, and a model is
neither. Writing one as a Person would state, in the form a machine acts on
without reading the page, that a person of that name exists.

The expected type is a soft constraint -- `rangeIncludes`, not a rule -- and
text in that position is read as a name. So the disclosure survives into the
markup and no claim is made that the header does not make. What it costs is
Article rich results, which these pages are not eligible for anyway: they carry
no image, which Google requires.

Decided on 2026-12-22, with the alternatives written out, because it is a
public statement about who wrote the articles and not a detail of the markup.

### What is left out

No `dateModified`: a published article is frozen, so the only thing that moves
is the markup around it, and a date there would report the last time somebody
ran the generator. The sitemap leaves out `lastmod` for the same reason.

No `isBasedOn` naming the datasets. The article names the commit it was written
against, and the pinned URLs at that commit are real addresses -- but which of
the three files an analysis actually read is recorded nowhere a generator can
check, and naming all three would be a claim nothing here could verify.

## A copy on another host

`huggingface.mjs` prepares a folder and uploads nothing. Running it is how the
copy is made; putting it where people look is somebody's deliberate act, and
the two are kept apart so that no test run, no merge and no hourly sync can
ever publish anything outside this repository.

```sh
node publish/huggingface.mjs <commit>        # default: HEAD
```

It takes the files with `git show`, so a folder names one commit and nothing
in it is a working tree that happened to be lying around. That commit has to
be on a remote branch, or it refuses: every link in the card is pinned to it,
and a commit only this checkout has resolves for nobody. Both hosts serve any
commit GitHub holds, on any branch -- checked, not assumed -- so `dev` is
enough, being merged and never rebased. If it refuses a commit you know is
pushed, `git fetch origin` and run it again. The folder is
gitignored: it is a snapshot that can be rebuilt from the commit it names, so
committing it would be committing derived data, and a stray copy would also
stop `ops/sync.sh`, which refuses to run with untracked files about.

### Why the price series does not go

The on-chain datasets are this project's own, computed here from a node's
block files and dedicated to the public domain. The daily price series is
Binance's. A card offering `license: cc0-1.0` over a folder containing it
would be this project granting rights it does not hold -- which is the one
mistake on another host that cannot be taken back, because by then the folder
has been indexed, mirrored and downloaded by people reading the licence as a
promise. So the price is named in the card and left out of the folder, and
`viewer/tests/huggingface.test.js` fails if it ever appears under any name.

### Why CSVs sit beside the JSON

Neither published file loads as it stands: `daily_amounts.json` is an object
keyed by day, and `daily_tx_size.json` is an array whose first element is a
header row. Both shapes are right for what the viewer does with them and wrong
for a dataset viewer that wants rows. The CSVs are those same rows in the shape
that host reads, the published files go along byte for byte, and a test reads
each CSV back and compares it to the file it came from.

Everything sits in one flat folder, because that is what an upload by hand
produces. The first copy put the published files in an `original/` subfolder
and they arrived flat, which left the card describing a layout that was not
there -- so the layout went rather than the card, and the CSVs are pinned by
name in the card's `configs` so that nothing is inferred from it.

That copy is a convenience, not a source. The addresses in `datasets/` are
where the data is, which is why the card pins its links to the commit here
rather than to the copy.

## Text written to be published somewhere else

`listings/` holds entry text for curated lists that other people maintain:
one file per list, in that list's own format, for the maintainer to open as
a pull request there. Nothing submits it, for the reason nothing here uploads
the Hugging Face folder.

It is tested, which a draft for another repository might not seem to deserve.
It deserves it because it is the only text here written to be published where
nobody here can edit it: an entry offering "CC0 Bitcoin data" on a list with
thirty thousand stars is this project licensing a price series it does not
hold, on a page a commit cannot correct. `viewer/tests/listings.test.js`
holds each entry to the catalogue and to its list's format.

`listings/README.md` also records which lists were checked and which were
rejected, with the measurement -- the date of the last *merged* pull request,
not the date of the last commit. The list this row was planned around turned
out to have 81,000 stars, commits every day, and nothing merged since 2021.
