---
title: Which earlier weeks looked like this one?
date: 2026-12-16
status: draft
summary: A search for the stretches of days whose candles most resembled a chosen stretch, and what followed them. It runs, it is honest about not being prediction, and its headline number is relative to the question asked.
written: Claude Opus 5
---

Each day is described by the shape of its candle rather than by its price —
range, net move, the two shadows, the body as a fraction of the range, the
direction — so a five-day stretch becomes a point in forty dimensions, and every
earlier stretch can be ranked by its distance from it. The outcomes of the
matched stretches are then read off. The tool's own documentation insists this
is analog search and not prediction, which is the right distinction and is where
its honesty ends.

What a run actually reports is more local than it looks. Similarity is
`exp(−distance / tau)`, and `tau` is the median distance among the candidates
*for that query*, so asking for similarity above 0.50 asks for a distance below
0.69 of this week's own median — a bar that moves with the week. One run over
2026-11-18 to 2026-11-22 found 32 analogs among 3,381 candidates at a tau of
8.05; the same threshold elsewhere returns none, which is a statement about
rarity rather than a setting to loosen. Two further things sit under the word
"statistical": matches may be drawn from *after* the query unless a flag is
asked for, and nothing anywhere compares the matched outcomes against all
windows, which is what ranking three thousand candidates makes necessary. The
code is in `archive/` and still runs, byte for byte as it did before the move;
`QUESTION.md` says what pinning a window would take, and why none is pinned yet.
