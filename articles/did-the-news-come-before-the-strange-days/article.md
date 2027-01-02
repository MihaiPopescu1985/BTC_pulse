---
title: Did the news come before the strange days?
date: 2027-01-02
status: published
summary: We have a list of days when Bitcoin behaved strangely, found without looking at any news. Now we count the economic news before those days, and before ordinary days in the same way, with the rules written down first.
question: Was there more economic news in the two days before Bitcoin's strange days than before ordinary ones?
answer: We found no sign of it. Before a strange day there were 1.8 entries of economic news on average, and before an ordinary day 1.6. Luck easily gives that. But we only counted the news, and did not weigh it, so a single important event, or even half as much news again, can be missed.
data: 711116fafa3245283f158f8d7e9fd956a96042e5
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

When the price of Bitcoin jumps, somebody soon explains it with the news. But there is news every day. So
the useful question is not whether something happened before a strange day. It is **whether more happened
than before an ordinary one.**

**We found no sign of that.** In the two days before a strange day there were
`#numbers.found.strange 1` entries of economic news on average. Before an ordinary day there were
`#numbers.found.ordinary 1`. But our list is short, so even a fair difference could stay hidden.

## Which days, and which news?

**The days** come from [another article](../when-did-bitcoin-behave-strangely/). There we looked for the
strangest moments of the market, where Bitcoin is traded, and of the chain, the public list of all
payments in bitcoin. We used only our own data. For most of the strange days we also picked an ordinary
day at random, from the same year and on the same weekday. That gives `#numbers.found.pairs count` pairs.

**The news** comes from
[Wikipedia's pages of current events](https://en.wikipedia.org/wiki/Portal:Current_events). There is one
for every day, written by volunteers, about the whole world. Each entry is a sentence or two with a link to
its source, and the entries are sorted by topic.

A script reads the pages of the two days before each date, and counts:

- the entries under "Business and economy";
- the entries under other topics that name bitcoin, a cryptocurrency or a blockchain.

So "economic news" means what Wikipedia's volunteers put under that heading, from a falling stock market
to a cancelled fair. **Hardly any of it is about Bitcoin.** Of the `#numbers.after_the_review.entries count` entries we
counted, `#numbers.after_the_review.naming_bitcoin.both count` name bitcoin, a cryptocurrency or a blockchain:
`#numbers.after_the_review.naming_bitcoin.strange count` before strange days and
`#numbers.after_the_review.naming_bitcoin.ordinary count` before ordinary ones.

Entries about the price of a cryptocurrency would be left out, but there were none before these days.

```method
{"method": "counted"}
```

**Why a script?** Some of the strange days are famous, and a person would search harder there. The script
treats every page alike.

**Why not the day itself?** A large move makes news. On the same day we can't tell which came first. Even the
news of the two days before can be an answer to a move that had already begun.

We [wrote the rules down](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/did-the-news-come-before-the-strange-days/QUESTION.md)
and [saved them](https://github.com/MihaiPopescu1985/BTC_pulse/commit/0859effb8b160bea18aa97e8bc293658a1af2489)
before we opened any page near these days. To try the rules, we had
used the pages of 200 other days, picked at random.

## Was there more news before the strange days?

Hardly. The two kinds of days look much alike in most of the chart:

```chart
{"chart": "news"}
```

On the right there is one difference: `#numbers.after_the_review.five_or_more.strange count` strange days had
five entries or more, and only `#numbers.after_the_review.five_or_more.ordinary count` ordinary day did. We
noticed that only in the chart, and with so few days it can easily be luck.

The difference is `#numbers.found.difference 1` entries on average. If strange and ordinary days were really
alike, luck would give a difference this large, or larger, `#numbers.found.p percent 0` of the time. The real
difference is probably somewhere between `#numbers.found.low 1` and `#numbers.found.high 1` entries. Zero is
in between, so there may be no difference at all. Below zero would mean less news before the strange days.

```method
{"method": "compared"}
```

By our rules, the answer is **no sign of it**. That is not the same as "no". At the upper end of that
range, strange days would have almost half as much news again as ordinary ones, and we could not tell.

## Why it matters to look at ordinary days

There was economic news before `#numbers.with_some.strange count` of the `#numbers.found.pairs count` strange
days. Without the ordinary days, we could have "explained" most of the list.

**But there was also economic news before `#numbers.with_some.ordinary count` of the
`#numbers.found.pairs count` ordinary days.** So finding some news before a strange day is, by
itself, no explanation.

## The market and the chain apart

These comparisons do not count for the answer. Each of the first two has only about half of the pairs:

| Entries on average | Strange | Ordinary |
|---|---|---|
| Market only | `#numbers.beside.market.strange 1` | `#numbers.beside.market.ordinary 1` |
| Chain only | `#numbers.beside.chain.strange 1` | `#numbers.beside.chain.ordinary 1` |
| The day itself (one page, not two) | `#numbers.beside.the_day_itself.strange 1` | `#numbers.beside.the_day_itself.ordinary 1` |
| All topics | `#numbers.beside.every_topic.strange 1` | `#numbers.beside.every_topic.ordinary 1` |

Before the market's strange days there was a little more news. Luck gives a difference like that
`#numbers.beside.market.p percent 0` of the time. For the news of all topics it is
`#numbers.beside.every_topic.p percent 0`. When we compare four things, one such low number is no surprise.

## What counting can't see

**Every entry counts as one, whether it matters to Bitcoin or not.** Three strange days of the market show
it:

- **`#numbers.strange_days.market.6.day date`.** The day before,
  [the page](https://en.wikipedia.org/w/index.php?oldid=1344546097) says that the American stock market had fallen so far that it
  was called a bear market. It also says that a video game fair was cancelled. Each is one entry.
- **`#numbers.strange_days.market.12.day date`.** The day before,
  [the page](https://en.wikipedia.org/w/index.php?oldid=1355485935) says that several countries froze the assets of the Russian
  central bank. This day has no ordinary day beside it, so it is not in our averages.
- **`#numbers.strange_days.market.15.day date`** has the most entries of all,
  `#numbers.strange_days.market.15.entries count`. [One page](https://en.wikipedia.org/w/index.php?oldid=1360234123) has
  a rate cut by the Chinese central bank, and also the import of buses to Sri Lanka.

It is easy to believe that some of this had to do with Bitcoin. Perhaps it did. But we chose these
examples after we knew the days, and that is exactly how one finds a cause for anything. They prove
nothing.

## See for yourself

These are all the strange days, with the two pages before each, as they stood at the end of 2026. "First" is
two days before, and "second" is the day before.

The market:

| Day | Entries | Pages before it |
|---|---|---|
| `#numbers.strange_days.market.0.day date` | `#numbers.strange_days.market.0.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1085605924), [second](https://en.wikipedia.org/w/index.php?oldid=1251139225) |
| `#numbers.strange_days.market.1.day date` | `#numbers.strange_days.market.1.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1085585822), [second](https://en.wikipedia.org/w/index.php?oldid=1086874870) |
| `#numbers.strange_days.market.2.day date` | `#numbers.strange_days.market.2.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1087929511), [second](https://en.wikipedia.org/w/index.php?oldid=1360684532) |
| `#numbers.strange_days.market.3.day date` | `#numbers.strange_days.market.3.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1088527508), [second](https://en.wikipedia.org/w/index.php?oldid=1088527638) |
| `#numbers.strange_days.market.4.day date` | `#numbers.strange_days.market.4.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1127423817), [second](https://en.wikipedia.org/w/index.php?oldid=1263824809) |
| `#numbers.strange_days.market.5.day date` | `#numbers.strange_days.market.5.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1256005150), [second](https://en.wikipedia.org/w/index.php?oldid=932108934) |
| `#numbers.strange_days.market.6.day date` | `#numbers.strange_days.market.6.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1355483387), [second](https://en.wikipedia.org/w/index.php?oldid=1344546097) |
| `#numbers.strange_days.market.7.day date` | `#numbers.strange_days.market.7.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1219351189), [second](https://en.wikipedia.org/w/index.php?oldid=1299430014) |
| `#numbers.strange_days.market.8.day date` | `#numbers.strange_days.market.8.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1384961690), [second](https://en.wikipedia.org/w/index.php?oldid=1343923221) |
| `#numbers.strange_days.market.9.day date` | `#numbers.strange_days.market.9.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1234718047), [second](https://en.wikipedia.org/w/index.php?oldid=1355334130) |
| `#numbers.strange_days.market.10.day date` | `#numbers.strange_days.market.10.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1058791194), [second](https://en.wikipedia.org/w/index.php?oldid=1315575225) |
| `#numbers.strange_days.market.11.day date` | `#numbers.strange_days.market.11.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1171038788), [second](https://en.wikipedia.org/w/index.php?oldid=1350374669) |
| `#numbers.strange_days.market.12.day date` | `#numbers.strange_days.market.12.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1099702567), [second](https://en.wikipedia.org/w/index.php?oldid=1355485935) |
| `#numbers.strange_days.market.13.day date` | `#numbers.strange_days.market.13.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1381595760), [second](https://en.wikipedia.org/w/index.php?oldid=1355490542) |
| `#numbers.strange_days.market.14.day date` | `#numbers.strange_days.market.14.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1184188773), [second](https://en.wikipedia.org/w/index.php?oldid=1179318274) |
| `#numbers.strange_days.market.15.day date` | `#numbers.strange_days.market.15.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1360234123), [second](https://en.wikipedia.org/w/index.php?oldid=1360234097) |
| `#numbers.strange_days.market.16.day date` | `#numbers.strange_days.market.16.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1252701876), [second](https://en.wikipedia.org/w/index.php?oldid=1251731032) |
| `#numbers.strange_days.market.17.day date` | `#numbers.strange_days.market.17.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1360237101), [second](https://en.wikipedia.org/w/index.php?oldid=1360237445) |
| `#numbers.strange_days.market.18.day date` | `#numbers.strange_days.market.18.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1257771322), [second](https://en.wikipedia.org/w/index.php?oldid=1239533058) |
| `#numbers.strange_days.market.19.day date` | `#numbers.strange_days.market.19.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1273135302), [second](https://en.wikipedia.org/w/index.php?oldid=1273135262) |
| `#numbers.strange_days.market.20.day date` | `#numbers.strange_days.market.20.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1392157021), [second](https://en.wikipedia.org/w/index.php?oldid=1350663100) |
| `#numbers.strange_days.market.21.day date` | `#numbers.strange_days.market.21.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1385331124), [second](https://en.wikipedia.org/w/index.php?oldid=1328601602) |
| `#numbers.strange_days.market.22.day date` | `#numbers.strange_days.market.22.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1316277384), [second](https://en.wikipedia.org/w/index.php?oldid=1316964459) |
| `#numbers.strange_days.market.23.day date` | `#numbers.strange_days.market.23.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1377303733), [second](https://en.wikipedia.org/w/index.php?oldid=1375576902) |
| `#numbers.strange_days.market.24.day date` | `#numbers.strange_days.market.24.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1389652807), [second](https://en.wikipedia.org/w/index.php?oldid=1392157369) |

The chain:

| Day | Entries | Pages before it |
|---|---|---|
| `#numbers.strange_days.chain.0.day date` | `#numbers.strange_days.chain.0.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1251751471), [second](https://en.wikipedia.org/w/index.php?oldid=1256031734) |
| `#numbers.strange_days.chain.1.day date` | `#numbers.strange_days.chain.1.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1088019755), [second](https://en.wikipedia.org/w/index.php?oldid=1093130617) |
| `#numbers.strange_days.chain.2.day date` | `#numbers.strange_days.chain.2.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1088529508), [second](https://en.wikipedia.org/w/index.php?oldid=1256032013) |
| `#numbers.strange_days.chain.3.day date` | `#numbers.strange_days.chain.3.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1135712639), [second](https://en.wikipedia.org/w/index.php?oldid=1364701239) |
| `#numbers.strange_days.chain.4.day date` | `#numbers.strange_days.chain.4.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1110216917), [second](https://en.wikipedia.org/w/index.php?oldid=1131735515) |
| `#numbers.strange_days.chain.5.day date` | `#numbers.strange_days.chain.5.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1344544359), [second](https://en.wikipedia.org/w/index.php?oldid=1131753064) |
| `#numbers.strange_days.chain.6.day date` | `#numbers.strange_days.chain.6.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1361189823), [second](https://en.wikipedia.org/w/index.php?oldid=1376871233) |
| `#numbers.strange_days.chain.7.day date` | `#numbers.strange_days.chain.7.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1082282531), [second](https://en.wikipedia.org/w/index.php?oldid=1338900856) |
| `#numbers.strange_days.chain.8.day date` | `#numbers.strange_days.chain.8.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1167489256), [second](https://en.wikipedia.org/w/index.php?oldid=1100576318) |
| `#numbers.strange_days.chain.9.day date` | `#numbers.strange_days.chain.9.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1361327850), [second](https://en.wikipedia.org/w/index.php?oldid=1086672248) |
| `#numbers.strange_days.chain.10.day date` | `#numbers.strange_days.chain.10.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1100898720), [second](https://en.wikipedia.org/w/index.php?oldid=1160336251) |
| `#numbers.strange_days.chain.11.day date` | `#numbers.strange_days.chain.11.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1099710414), [second](https://en.wikipedia.org/w/index.php?oldid=1090094699) |
| `#numbers.strange_days.chain.12.day date` | `#numbers.strange_days.chain.12.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1095552176), [second](https://en.wikipedia.org/w/index.php?oldid=1096693663) |
| `#numbers.strange_days.chain.13.day date` | `#numbers.strange_days.chain.13.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1363092512), [second](https://en.wikipedia.org/w/index.php?oldid=1256033219) |
| `#numbers.strange_days.chain.14.day date` | `#numbers.strange_days.chain.14.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1352288263), [second](https://en.wikipedia.org/w/index.php?oldid=1360225140) |
| `#numbers.strange_days.chain.15.day date` | `#numbers.strange_days.chain.15.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1267611604), [second](https://en.wikipedia.org/w/index.php?oldid=1362425001) |
| `#numbers.strange_days.chain.16.day date` | `#numbers.strange_days.chain.16.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1313083191), [second](https://en.wikipedia.org/w/index.php?oldid=1365915310) |
| `#numbers.strange_days.chain.17.day date` | `#numbers.strange_days.chain.17.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1309259654), [second](https://en.wikipedia.org/w/index.php?oldid=1336832691) |
| `#numbers.strange_days.chain.18.day date` | `#numbers.strange_days.chain.18.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1339362338), [second](https://en.wikipedia.org/w/index.php?oldid=1360234940) |
| `#numbers.strange_days.chain.19.day date` | `#numbers.strange_days.chain.19.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1361624568), [second](https://en.wikipedia.org/w/index.php?oldid=1345782742) |
| `#numbers.strange_days.chain.20.day date` | `#numbers.strange_days.chain.20.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1348955987), [second](https://en.wikipedia.org/w/index.php?oldid=1377006072) |
| `#numbers.strange_days.chain.21.day date` | `#numbers.strange_days.chain.21.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1370553105), [second](https://en.wikipedia.org/w/index.php?oldid=1373902215) |
| `#numbers.strange_days.chain.22.day date` | `#numbers.strange_days.chain.22.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1382052379), [second](https://en.wikipedia.org/w/index.php?oldid=1384802629) |
| `#numbers.strange_days.chain.23.day date` | `#numbers.strange_days.chain.23.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1384458916), [second](https://en.wikipedia.org/w/index.php?oldid=1384458512) |
| `#numbers.strange_days.chain.24.day date` | `#numbers.strange_days.chain.24.entries count` | [first](https://en.wikipedia.org/w/index.php?oldid=1392157369), [second](https://en.wikipedia.org/w/index.php?oldid=1392579219) |

Five of these days have no ordinary day to compare them with, and were left out of the count above. The
pairs are in the
[results](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/did-the-news-come-before-the-strange-days/results.json)
of this article.

## What this cannot tell you

- **That nothing outside matters to Bitcoin.** When we tried our rules on made-up lists, they often missed
  a difference of one entry. They
  [mostly found one of two entries](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/did-the-news-come-before-the-strange-days/QUESTION.md#what-the-rules-do-on-made-up-days).
- **Whether one important event was behind one strange day.** We compared averages.
- **What fast news does.** If the market moves within hours, the news is on the page of the day itself.
- **What happens inside Bitcoin.** A change in its software, or a large exchange that tidies up its coins,
  would hardly be on these pages. That matters most for the chain.
- **What news about Bitcoin itself does.** These pages have hardly any. Another source would be needed.
- **What dates known in advance do,** such as the interest rate decisions of the US central bank. They need
  an article of their own.
