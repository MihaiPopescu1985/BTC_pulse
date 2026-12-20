# publish

Turns documents into the form they are published in. Today that is one
program: `articles.mjs`, which writes `articles/<slug>/index.html`.

## Why there is a program here at all

`GUIDELINES.md` draws the line this folder sits on. Derived *data* is never
committed, because a stale number misleads a reader. A *document* is the other
case: it states something rather than answering a question the reader is still
forming, it is read far more often than it changes, and it has to be legible to
a reader that executes nothing -- which is most of what reads the web now, and
nearly all of what reads it on an agent's behalf. So a document is generated
offline, committed, and held to its sources by a test.

That bargain is only safe with one writer and one test. This folder is the
writer; `viewer/tests/published-pages.test.js` is the test. It regenerates
every page and fails on the first byte that differs, so a page cannot quietly
stop being the article it was made from. The fix when it fails is never to edit
the page:

```sh
node publish/articles.mjs
```

## Why it is not in `viewer/`

The viewer has no build step, and nothing here is one: no file the viewer
serves is compiled, bundled or installed, and every module in it still runs in
the browser exactly as it is written. What this program does is import those
same modules and ask them for an article's markup without a browser attached.
Putting it inside `viewer/` would have invited the opposite reading.

## Why it imports the viewer's modules instead of having its own

So that there is nothing to keep in step. Every sentence on a generated page --
the byline, the provenance line, each figure's caption, the prose itself -- is
composed by the module that composes it for the browser. A second
implementation here would be a second thing to be wrong, and the kind of wrong
that no test of either half would catch.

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
