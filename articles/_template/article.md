---
# Replace all of these. A comment goes on a line of its own: anything after a
# value is part of it. `data` is the 40-character commit the analysis pinned --
# a draft that has not run one leaves the line out.
title: The question, as a reader would ask it
date: 0000-00-00
status: draft
summary: One sentence, shown in the list once this is published.
question: One line, the question this asks. Left out by an article that measures nothing.
answer: One line, what it found. Written last, and only once the analysis has run.
data: 0000000000000000000000000000000000000000
---

The article. Every number in it comes from `results.json`, and nothing in it is
typed from memory or from a run that is not the committed one. A figure is
cited by the name the analysis gave it, never written out: the excess kurtosis
was `#numbers.excess_kurtosis 2`, measured over `#meta.n count` days to
`#meta.last_day date`. After the key may come a format -- `percent`, `count`,
`date`, `sci` -- and a number of decimals; with neither, the value arrives with
every digit the analysis measured it to.

A key the results do not hold shows up in the sentence it was going into, and
fails the tests. That is the point of citing rather than typing: a figure the
analysis never produced cannot reach a reader.


The method is shown from the file that ran, not retyped beside it:

```method
{"method": "main"}
```
