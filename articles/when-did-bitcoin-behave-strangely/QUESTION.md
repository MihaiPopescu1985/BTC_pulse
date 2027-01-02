# When did Bitcoin behave strangely?

**Written:** before the analysis

What was known on 2026-12-31:

- **Some strange days of the market are published already.**
  `is-there-a-hidden-force-behind-bitcoin` lists the ten strongest days of the market's
  force in each of its two parts, and `does-a-storm-in-the-market-start-suddenly` lists the
  peaks of 93 storms. Many of them will be found again here.
- **On the chain**, the catalogue says how the days of the halvings looked. On 2024-04-20 the
  fees were far above the usual.
- **The two sides are linked on the same day**, as `does-the-price-move-first-or-the-chain`
  says. Whether their strangest moments fall together has not been measured.
- The rules below were tried on made-up days only.

## Question

It is easy to take an event from the news and find something in the data that seems to fit it.
So this article goes the other way, as the maintainer proposed on 2026-12-31: **first the strange
moments are found, from our data alone. Only later does anybody look for what caused them.**

**When did the market and the chain behave most strangely, and did they do it at the same
time?**

The first half gives a list. The second half can come out either way, and it says where to
look: if both are strange at the same moments, one cause may reach both. If not, there are two
separate searches.

## Data

The daily datasets of the site, at commit
`711116fafa3245283f158f8d7e9fd956a96042e5`: `daily_price.json`,
`daily_amounts.json`, `daily_tx_size.json`, `daily_fees.json` and
`daily_coins.json`. Last day used: **2026-12-30**. The method needs 26 weeks before
its first day, so the days compared are the 3,241 from 2018-02-15.

The six measures are those of `is-there-a-hidden-force-behind-bitcoin`:

| Side | Measures |
|---|---|
| Market | How far the price travelled, `ln(high / low)`; how much was traded, `ln(volume)` |
| Chain | How much bitcoin moved, `ln(amount)`; how many transactions, `ln` of the eight bands added up; what a transaction paid, `ln(median_rate)`; whether coins were merged or split, `ln(spent / created)` |

## Method

**1. How unusual was each value for its time?** From each value is subtracted the median of the
same weekday in the 13 weeks before (`pandas`, `rolling(13).median()`). The rest is divided by
its own usual size: the median, without the sign, of the 91 days before
(`rolling(91).median()`). So a day is compared only with the months before it, and a wild year
does not hide the strange days of a calm one.

**2. How strange was the day?** For each side by itself, one number: how far the day is from an
ordinary day, given how the measures usually move together. It is the robust distance of
`sklearn.covariance.MinCovDet` (`random_state=20261231`, `mahalanobis`), fitted on all the days.
It counts a large move, and also measures that usually go together and that day did not.

**3. The 25 strangest moments of each side.** The days are taken from the strangest down. A day
less than 15 days from one already taken belongs to the same moment. It stops at 25.

**4. Do they fall together?** A moment of the market is **matched** when the chain has one at most
3 days away, before or after. To know what luck gives, all the chain's moments are moved in time
by the same number of days, and the end is joined to the beginning. That is done for every number
of days from 60 up to 60 less than the whole. `p` is the share of the moves that match at least as
many, with the real one counted in.

The limits (13 weeks, 91 days, 25 moments, 15 days, 3 days) are judgements, set before looking.

## What would count as an answer

Read from the top; the first line that fits is the answer.

| | Result | Answer |
|---|---|---|
| 1 | `p` is 0.05 or more | **Apart.** They fall together no more than luck gives |
| 2 | 9 or more of the 25 are matched | **Together.** The strangest moments are often the same ones |
| 3 | Anything else | **Sometimes.** More than luck gives, but most are separate |

**There will be 25 moments on each side whatever the data are**, because the rules ask for 25. So
the number is not a finding. Even days made of luck have 25 strangest ones.

**Reported beside it, deciding nothing:**

- for each moment: its strangest day, how strange it was, and which measure was the furthest from
  its usual value, and in which direction;
- how many moments there are in each year;
- the matches with 1 and with 7 days instead of 3, and with 15 and with 40 moments instead of 25.

## The list for the search

What comes after this article is a search for causes, and it has a trap: **on almost any day,
something happened in the world.** Whoever looks for a cause will find one. So the analysis also
writes down **ordinary days**, to be searched in the same way.

- **One for each moment**, from the same year and on the same weekday.
- It is at least 15 days from every moment of both sides, and from the other ordinary days. On both
  sides it is among the calmer half of the days.
- It is drawn at random from the days that fit (`numpy.random.default_rng(20261231)`). If no day
  fits, that moment has none, and the article says so.

The search itself is another article, with rules of its own. Three things are fixed now:

1. **The list does not change** once it is written, whatever is found.
2. **Strange and ordinary days are searched in the same way**: the same sources, the same time
   around the day, and the same definition of an event. They are mixed, and whoever searches is not
   told which is which.
3. **If the ordinary days have as many events as the strange ones, the events explain nothing.**

## What the rules do on made-up days

60 made-up sets of each kind. Each measure had its own memory, its wild days, its growth and its
weekly rhythm.

| What was put in | Together | Sometimes | Apart |
|---|---|---|---|
| Nothing shared | 0% | 3% | 97% |
| 15 events on each side, none shared | 0% | 5% | 95% |
| A link on all days, and no events | 0% | 8% | 92% |
| 5 shared events, and 15 on each side | 2% | 93% | 5% |
| 10 shared events, and 10 on each side | 43% | 57% | 0% |
| 20 shared events | 100% | 0% | 0% |
| 20 shared events, half as large | 13% | 82% | 5% |

Luck alone matches one or two of the 25. Of the large shared events, about 85% were in the list of
the market, and 47% of those half as large.

## What no result here can show

- **What caused anything.** That is the next article.
- **Changes that come and stay.** Each day is compared with the 13 weeks before it, so a new level
  becomes the usual one. On made-up days, a step on the chain that stayed was found on time in only
  about two of three sets. What changed on the chain around 2023 needs a method of its own.
- **That a strange moment had a cause.** Some days are strange by luck.
- **That the search will be blind.** Some of these days are famous. Whoever searches may know them,
  and hiding which is which helps only with the others.
- **Anything that lasted less than a day**, or that shows in none of the six measures.
- **Anything about tomorrow.** The days are found by looking back.

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-31, as written above.

Two things were noticed afterwards. They change nothing above, and the article has to say them:

- **A day can be extreme and not be on the list.** On the halving of 2024-04-20 the fees were
  very high, and the day is only the 154th strangest of the chain. The fees had been jumping for
  months, so a large jump was less unusual for its time.
- **Five moments have no ordinary day**, because no day of their year fits the rules.

For the text, on the same day, a few counts were added to the results: what stood out on the chain's
moments, how many of those with much merging were Sundays, how far the first moment of the market is
ahead of the second, and the rank of the halving. They describe the list and decide nothing.

**After a review of the article, on the same day,** the text was corrected and a few more figures
were added. The rules, the list and the answer stay as they were.

- **The list of the market depends on how the distance of the price is measured.** The amount traded
  is taken as a logarithm of itself, and the distance is `ln(high / low)`, which is not. So the
  distance has much larger jumps, and it leads in all 25 moments. With the logarithm of the distance,
  only 5 of the 25 days are the same. The two sides are still apart.
- **The dates alone give some of the strange days away.** Ordinary days are at least 15 days from all
  others, and strange days of the two sides need not be. So 17 of the 50 can be told.
- **A moment is held by its strangest day alone.** A day that is nearly as strange, some days before
  it, is not on the list.

For the search this adds three rules to the three above: whoever searches gets one date at a time, in
random order, and never the whole list; an event has to be from before the move, and news about the
price itself does not count; and the five moments without an ordinary day are searched, and left out
of the comparison.
