---
title: How to check a number on this site
date: 2026-12-15
status: draft
summary: Where the figures come from, why they are computed in your browser rather than typed, and how to see the data exactly as an article saw it.
data: 1d757a8206342e15116049ee8c24834ed0a04729
---

Every figure in these articles is computed while you read it. Nothing is typed
into the prose by hand, and nothing is stored as a result. When this sentence
says bitcoin closed at `=close(2017-08-17)` on `=day(2017-08-17)`, the page has
just read that day out of the price dataset and formatted it. If the dataset
changes, the sentence changes with it.

That is a deliberate trade, and it has a cost worth naming.

## Where the numbers come from

Three files, and nothing else:

- **the daily close**, from `2017-08-17` onward,
- **the total bitcoin in transaction outputs**, per day,
- **the count of main-chain transactions**, split into eight bands by the value
  of their outputs, from `2009-01-03` onward.

They are built by reading Bitcoin Core's block files directly, not by asking an
API. Days are UTC days, everywhere, so a reader in Bucharest and a reader in
Los Angeles are shown the same day. The day still in progress is left out of
every chart: a part-day is not a small day, it is an incomplete one, and
plotting it draws a collapse at the right-hand edge that is not in the data.

## What a computed number cannot do

A computed number is never stale. The sentence around it can be.

On `=day(2017-08-17)` the smallest band — transactions worth under 0.001 BTC —
was `=share(0-0.001 BTC, 2017-08-17)` of all main-chain transactions. On
`=day(2026-12-12)` it was `=share(0-0.001 BTC, 2026-12-12)` of
`=transactions(2026-12-12)` of them. "A rounding error" was a fair description
of the first and is nonsense about the second, and no amount of recomputing the
figure would have fixed the words beside it. Here is the whole of it, drawn
from the data as it stands while you read this:

```chart
{"chart": "bands", "from": "2017-08-17"}
```

So each article also writes down what its prose is leaning on, and a test
checks those statements against the published data. When one stops holding, the
test names the paragraph to read again. It does not correct it. A sentence is
not a number and cannot be regenerated.

```claims
share(0-0.001 BTC, 2026-12-12) > 50
share(0-0.001 BTC, 2017-08-17) < 5
close(2017-08-17) < 5000
transactions(2026-12-12) > 500000
```

## Seeing it yourself

Every link from an article into the charts carries the commit the article was
written against, so it opens the data as the author had it rather than as it
stands today. The page says so when you arrive, and offers the way back to
current data in one click.

The figure above is drawn from the data as it stands now. The link under it
opens the same window on the dashboard, where the period can be moved, against
the data this article was written against. [The price over the same
period](index.html?from=2017-08-17&to=2026-12-12&charts=price) is beside it,
and carries the same commit.

From the dashboard, **Copy link** gives you the same kind of link for whatever
you are looking at: the period, the charts, the scale, and the data pinned to
the commit it came from. It will show the same numbers in a year.
