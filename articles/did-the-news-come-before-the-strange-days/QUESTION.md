# Did the news come before the strange days?

**Written:** before the analysis

What was known on 2027-01-02:

- **The days are fixed.** `when-did-bitcoin-behave-strangely` found the 25 strangest moments of the
  market and the 25 of the chain, from our data alone. Beside them it drew 45 ordinary days at random.
  This article uses that list and adds nothing to it.
- **Some of the strange days are famous**, and whoever wrote these rules knows the list. That is why the
  search below is done by a script, which treats every day alike.
- **The source was looked at, but not on our days.** Its pages were opened for 200 days drawn at random,
  each more than 7 days from every day on the list. Of those, 75 had economic news. No page near a listed
  day was opened.

## Question

On almost any day something happens in the world. So finding an event before a strange day means
nothing by itself. The question is whether there is **more** of it than before ordinary days:

**Was there more economic news in the two days before Bitcoin's strange days than before ordinary
ones?**

## Data

- **The days**: `search_list`, `moments` and `ordinary` in the `results.json` of
  `when-did-bitcoin-behave-strangely`, at commit `75fdf1b`.
- **The news**: the daily pages of
  [Wikipedia's Current events portal](https://en.wikipedia.org/wiki/Portal:Current_events). There is one
  for every day, written by volunteers around that day, sorted by topic, with a source for each entry. It is
  about the whole world and not about Bitcoin. Nobody chose it because it fits our data.

Each page is read as it stood at the end of 2026: the last revision before 2027-01-01 00:00 UTC. The
numbers of the revisions are written down, so that anybody can read the same pages. The text belongs to its
authors (CC BY-SA). We publish only counts and links.

## Method

**1. What is an entry?** A line of the page that begins with `*` and has a link to a source outside
Wikipedia.

**2. Which entries count?** Those under the topic "Business and economy", and those under any other topic
that name bitcoin, a cryptocurrency or a blockchain. An entry that names one of the three **and** also
speaks of a price, a value or a record high is left out: the news must not be the move itself.

**3. Which days?** The **two days before** the strange or ordinary day. Not the day itself: a large move
makes news, and a daily page does not say which came first.

**4. The comparison.** Each ordinary day belongs to one strange moment, with the same weekday and the same
year. So there are 45 pairs, and for each the entries before the ordinary day are subtracted from those
before the strange one. The figure is the average of the 45 differences.

- **Is it luck?** In each pair the two days are exchanged at random, 9,999 times
  (`scipy.stats.permutation_test`, `permutation_type="samples"`, one-sided). That gives `p`.
- **How large could it be?** A 95% range for the average (`scipy.stats.bootstrap`,
  `method="percentile"`, 9,999 resamples).

Both with `numpy.random.default_rng(20270102)`. The two days, the topic and the limit of one entry below are
judgements, set before looking.

**What changed from the plan.** The article before this one said that somebody who had not read it would
search one date at a time. A script is stricter than that: it has no memory of famous days, and it uses
the same definition on every page. Its price is that it only counts. It cannot see how important an event
was.

## What would count as an answer

Read from the top; the first line that fits is the answer.

| | Result | Answer |
|---|---|---|
| 1 | `p` is below 0.05 | **Yes, there was more.** It is a sign, and not a proof of a cause |
| 2 | The 95% range ends below one entry | **No sign of it.** If there is a difference, it is less than one entry on average |
| 3 | Anything else | **Undecided** |

**Reported beside it, deciding nothing:**

- the same for the market's moments and for the chain's, each by itself: about half of the pairs each, so
  only a very large difference would show;
- the same for the strange day itself, where the move may have made the news;
- the same for all entries of all topics, to see whether the whole world was louder;
- how many days of each kind had no such entry at all;
- the five moments without an ordinary day, with their counts;
- links to the pages of all the strange days, so that readers can look for themselves.

## What the rules do on made-up days

600 made-up lists of each kind, with counts drawn from the 200 pages far from our days:

| What was put in | Yes | No sign | Undecided |
|---|---|---|---|
| No difference | 5% | 92% | 3% |
| One more entry before 3 of 10 strange days | 25% | 66% | 9% |
| One more entry before half of them | 48% | 40% | 11% |
| Two more entries before 3 of 10 | 57% | 26% | 18% |
| Two more entries before half of them | 92% | 2% | 6% |

**So the rules find a large difference, and often miss a small one.** If news came before only a few of the
strange days, the answer will probably be "no sign", and the article has to say that.

## What no result here can show

- **What caused a strange day.** More news before strange days could also come from restless times, which
  have both more news and wilder prices.
- **That nothing outside mattered.** One important event counts as much as a small one. And news that
  reached the market within hours is on the page of the day itself, which does not count.
- **Causes that the portal does not report.** A change in Bitcoin's software, or a large exchange that tidies
  up its coins, would hardly be there. That matters most for the chain.
- **Dates known in advance**, such as the interest rate decisions of the US central bank. They need a list
  of their own, and could be counted on the day itself, because the move cannot have caused them.
- **Anything about tomorrow.**

## Changes to the method after looking

The method is unchanged. The analysis was run on 2027-01-02, as written above.

One thing was noticed afterwards: one page calls its topic "Business and finance". By the rules it does not
count. Counting it as well gives the same answer.

**After a review of the article, on the same day,** the text was corrected and a few figures were added. The
rules, the count and the answer stay as they were.

- Only 6 of the 152 entries name bitcoin, a cryptocurrency or a blockchain. So this is a count of the world's
  economic news, and not of news about Bitcoin.
- The rule about prices left nothing out before the days that were compared.
- Three of the strange days are in March 2020, and they make up 6 of the 8 entries that the strange days have
  more than the ordinary ones. They belong to one crisis, so the 45 pairs are not quite independent.
