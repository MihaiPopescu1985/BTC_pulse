---
name: writing-an-article
description: How to write an article in BTC_pulse - the order of the work, pre-registering what would count as an answer, citing figures instead of typing them, and the review before publishing. Use when starting a new article, writing or revising an article's text, reviewing one, or publishing a draft.
---

# Writing an article

An article asks one question and answers it from data, offline, at a commit it
names. The point is not the finding. The point is that a reader can check it.

**The rules live in `AGENTS.md`** -- the folder, draft or published, freezing,
reuse by copying, the standalone analysis. **The shape lives in
`articles/_template/`** -- `QUESTION.md` says what to pre-register, and
`article.md` shows the citation and method blocks. This file is neither. It is
what the pilot cost us to learn, written down so the next article does not pay
again.

## The order, and why it is an order

1. **`QUESTION.md`, before looking.** The question, the data, the method by
   library call, and what would count as an answer.
2. **`analysis.py`, then `results.json`.** The analysis is the only writer of
   the results.
3. **The text, from the results.** Every figure cited by key.
4. **A cold review**, by someone who did not write the analysis.
5. **Publish**: the status in the header, the entry in `articles/index.json`.

Step 1 is before step 2 because a threshold chosen after seeing the number is
not a threshold. Step 4 is a separate step because the person who wrote the
analysis cannot see what the text no longer says out loud.

## Pre-registering: the gaps are in the conjunctions

Writing three outcomes is not the same as covering the space. The pilot set
"no detectable direction" at *up to three crossings **and** both Ljung-Box
p-values above 0.05*, and "yes" at *many crossings **with** tiny p-values*. It
measured four crossings at p = 0.007 -- past the no, short of the yes, and past
the two-or-three named undecided. The grid looked exhaustive and had a hole in
it, because each outcome was a conjunction of two criteria and the result split
them.

So: when an outcome joins two criteria with "and", say what happens when they
disagree. Check the grid by asking what a result *between* your branches looks
like, before you have one.

When it happens anyway, it goes in **"Changes to the method after looking"**,
dated, and the sections above stay as they were written. A method that changed
because of what the data showed is a weaker claim than one that did not. Saying
so keeps it a claim; hiding it makes it a wrong one.

## Every figure is cited, never typed

`` `#numbers.excess_kurtosis 2` ``, not `15.75`. A mistyped digit reads exactly
as plausibly as a right one and no test can catch it; a mistyped key shows up
in the sentence it was going into and fails a test.

This is the rule that is easiest to break while writing prose, because prose
wants a number in the middle of a clause. **Before handing over, read your own
text for digits** and ask of each one whether it came from the results. The
pilot's own audit caught two typed figures, then caught two more after the
corrections -- including one derived in prose from a figure rather than cited,
which is the same fault wearing a sentence.

A figure that no analysis produced has no business in an article, including a
figure you computed in your head from two that it did.

## A section answers the question it asked

The failure to watch for is a section that quietly answers an adjacent,
easier question. Statistical significance in place of size is the common one,
and it has its own skill -- see `statistics-for-articles`.

The pilot's Size section now does this correctly and is worth copying as a
model: it reports p-values "not borderline", then says in the next sentence
that they "are about certainty, not about size", gives the correlation as
modest, and ends by naming what the figures *do not* answer and what it would
take to settle. Saying what you did not measure is not a hedge. It is the
sentence that stops a reader over-reading the one before it.

## The method fold shows the function that made the number

A `method` block cuts a function out of the `analysis.py` that ran. Check that
the function it names is the one that produced the figures in the paragraph
above it -- the pilot showed `shape()` over a table that `tails()` had built.
Nothing catches this but reading it, because both are real functions and both
slice correctly.

## The review

Give the reviewer the article's files and nothing else -- no history, no
explanation of what you meant. What you are testing is whether the text stands
without you beside it. Ask them for the question the article asks, the answer it
gives, anything the figures do not support, and anything a section claims that
its own method cannot establish.

Then verify the findings against the results before acting on any of them. Some
will be wrong. A reviewer reading cold also reads fast.

## Inconclusive is publishable

"We looked and found nothing" is an answer, and an article that reports one is
worth more than an article that found something by trying until it did. What
is not publishable is an outcome that could not have failed to confirm the
question.
