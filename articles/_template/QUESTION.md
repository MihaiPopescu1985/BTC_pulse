# The question

**Written:** before the analysis | reconstructed afterwards

One of the two, and it is not a formality. *Before the analysis* is the honest
default: the question and the method are written down, and only then are the
results looked at. *Reconstructed afterwards* says this note was written from
code that already existed, which is the case for anything migrated -- and a
reader is entitled to know which of the two they are reading.

## Question

One question, in the words a reader would use. Not "analyse the returns".

## Data

Which datasets, at which commit, and the last day used. The same values the
analysis pins, so a disagreement between this note and the code is visible.

## Method

Which statistics, which tests, and which library call computes each. Name the
function: `scipy.stats.kurtosis`, `statsmodels.tsa.stattools.acf`. A method
that cannot be named this way is a method that was written by hand, which is
not allowed.

## What would count as an answer

Decided before looking. What result would make the answer yes, what would make
it no, and what would leave it undecided -- an outcome that cannot fail to
confirm the question is not an answer to it.

## Changes to the method after looking

Dated, kept, and never quietly folded back into the sections above. A method
that changed because of what the data showed is a weaker claim than one that
did not, and hiding the change is what turns a weaker claim into a wrong one.
