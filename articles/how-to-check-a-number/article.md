---
title: How to check a number on this site
date: 2026-12-17
status: published
summary: Every figure in an article was measured once, by a script you can run yourself, and committed beside the text. Here is how to check one.
data: dd395c08e29bd7eb5435e36c475a783559b34930
---

Take any number in an article here. You can get it yourself, from the raw data,
and check that it is the number we got.

Not approximately. The same bytes.

## How a figure gets into an article

Each article has a folder, and in it a script called `analysis.py`. The script
reads the datasets over the network at a commit it names — a fixed point in
this repository's history, not "the data as it stands" — and writes every
figure it measured into a `results.json` beside the text. That file is
committed with the article and never changes again.

The prose does not then type those figures. It names them:

```text
An excess kurtosis of `#numbers.excess_kurtosis 2`, where a normal
distribution has 0.
```

The page looks the key up when you load it. If the key is not in the results,
the sentence shows the failure where the figure should have been, and a test
refuses to pass. Which is the point: **an article cannot state a figure its own
analysis did not produce.** A mistyped digit reads exactly as plausibly as a
correct one and nothing could ever catch it; a mistyped key catches itself.

The script decides what the figure is. The sentence decides how much of it to
show — how many decimals, whether to write a percentage or a date — so an
article can round for readability without the rounding becoming the record.

## Checking one

Clone the repository, go to the article's folder, and run its script:

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python analysis.py
```

The pinned versions of numpy, scipy, statsmodels and the rest are in that
`requirements.txt`, and the commit the data is read at is at the top of
`analysis.py`. Run it and compare the `results.json` it writes against the one
committed. They are the same file, byte for byte — the repository's own tests
check exactly that, by rerunning every article's analysis and comparing.

If they ever differ, something is wrong and we would like to know.

## What that costs

A figure measured once cannot go stale, because it is not a claim about now. It
is a claim about a particular day's data, and the article says which day in its
byline.

The cost is that it will not improve either. When there is more data, the
answer does not quietly update: someone has to ask the question again, in a new
article, which links back to the old one. The old one stays as it was. That is
deliberate — an article is a thing somebody wrote on a date, not a dashboard
with prose around it — but it means a number here can be a year old, and the
byline is where you find out.

## Two kinds of chart

A chart in an article is drawn from one of two places, and the footer at the
bottom of each article says which.

Most are drawn from that article's own `results.json`: frozen, matching the
figures in the sentences around them, and showing the data as it was when the
analysis ran. Those carry no link to the dashboard, because there is nothing
there that shows the same thing.

The rest are drawn from the published datasets as they stand while you read,
like this one:

```chart
{"chart": "bands"}
```

That one will look different next month. The link under it opens the same
window on the dashboard, pinned to the commit this article names, so you can
see what the author saw and then step forward to now.

## Where the data itself comes from

Three files, and nothing else: the daily close, the total bitcoin in
transaction outputs per day, and the count of main-chain transactions split
into eight bands by the value of their outputs.

They are built by reading Bitcoin Core's block files directly, not by asking an
API. Days are UTC days, everywhere, so a reader in Bucharest and a reader in
Los Angeles are shown the same day. The day still in progress is left out of
every chart: a part-day is not a small day, it is an incomplete one, and
plotting it draws a collapse at the right-hand edge that is not in the data.

## Reading the method, not just the result

Articles here fold in the code that produced each section — not retyped into
the prose, but cut out of the `analysis.py` that ran, with the file and the
line numbers in the summary. Open one and you are looking at the function that
made the number in the paragraph above it.

Retyping would be worse than useless. Prose showing code that no longer matches
the analysis reads exactly like prose showing code that does, so a reader would
have no way to tell, and neither would a test.

## Seeing the data as the author did

Every link from an article into the charts carries the commit the article was
written against, so it opens the data as the author had it rather than as it
stands today. The page says so when you arrive, and offers the way back to
current data in one click. [The price](index.html?charts=price) is beside this
one, and carries the same commit.

From the dashboard, **Copy link** gives you the same kind of link for whatever
you are looking at: the period, the charts, the scale, and the data pinned to
the commit it came from. It will show the same numbers in a year.
