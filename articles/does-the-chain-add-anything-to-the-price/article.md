---
title: Does the chain add anything to the price?
date: 2026-12-30
status: draft
summary: The price's own past says a little about its next day. We want to measure whether a prediction gets better when it also knows what happened on the Bitcoin network, with the rules for the answer written down first.
question: If we already use the price's own past to predict its next day, does the prediction get better when we also use what the Bitcoin network shows?
data: 6a3ed7e065be6a20989f310e51f31bf4a880fc28
written: Claude Opus 5.6
---

Every bitcoin payment is written in a public record, the chain. In
[another article](../does-the-price-move-first-or-the-chain/) we asked whether the chain or the price
moves first, and we could not show that either does. **But the chain could still be useful.** It may
know something about tomorrow that the price does not already tell us.

This article will measure it. We make two predictions of the same day. One knows only what the
price did before. The other knows that, and also what the chain showed. If the chain adds something,
the second one should be closer to what happened. We ask this for how far the price travels in
a day, and for which way it goes.

**It has been measured, and the text is not written yet.** The method, and what counts as an
answer, are written down in `QUESTION.md`, and the figures are in `results.json`.
