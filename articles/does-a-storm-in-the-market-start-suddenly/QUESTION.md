# Does a storm in the market start suddenly?

**Written:** before the analysis

What was known on 2026-12-31:

- `is-there-a-hidden-force-behind-bitcoin` found that how far the price travels and
  how much is traded are unusual on the same days. It called this the market's
  force, and said that it comes in storms: a strong day is usually followed by
  another one.
- That memory says nothing about the shape of a storm. It is the same number
  whether storms start at once and fade slowly, or the other way round.
- That article lists the ten strongest days of each period. Some of them are next
  to each other. What happened in the days around them was not looked at.
- **We expect a sudden start and a slow end**, because that is what is usually said
  of other markets. It was not measured here before.
- **All the days have been used before**, for other questions. No days are left that
  nobody has looked at, so new storms will be the real test.

## Question

Some weeks the price travels far and a lot is traded, and then it calms down.
**Does such a storm start suddenly and fade slowly, does it build up and end at
once, or is it the same on both sides?**

It is not about whether the price rises or falls.

## Data

`daily_price.json`, at commit `711116fafa3245283f158f8d7e9fd956a96042e5`, from
2017-08-17 to **2026-12-30**. Six weeks at each end are needed for the comparison
below, so 3,339 days are judged, from 2017-09-28 to 2026-11-18.

## Method

**1. How strong is a day?** Two measures: how far the price travelled,
`ln(high / low)`, and how much was traded, `ln(volume)`. From each is subtracted the
median of the same weekday over 13 weeks: the day's own, the six before and the
six after (`pandas`, `rolling(13, center=True).median()`). That removes the weekly
rhythm and the slow growth. Each is then ranked among all the judged days, from 0
to 100 (`rank(pct=True)`), and **the strength of a day is the average of the two**.
An ordinary day is near 50.

The earlier article compared a day only with the weeks before it. Here both sides
are used, on purpose. A comparison with the past alone treats the days before and
after a storm differently, and that is the very thing being measured. The price of
this is that a day's strength is known only six weeks later.

**2. What is a storm?** A day with a strength of 90 or more, and the strongest of
the 10 days before it and the 10 days after it. That day is the **peak**. Two peaks
are never less than 11 days apart, unless they are exactly equal, and then only the
first is kept.

**3. Which side is stronger?** For each storm: the average strength of the 7 days
after the peak, less the average of the 7 days before it. A whole week on each side
holds every weekday once. The peak itself is in neither.

**4. The figure that decides** is the median of these differences over all storms
(`numpy.median`). With it:

- whether luck could give it: the Wilcoxon signed-rank test
  (`scipy.stats.wilcoxon`);
- its range: the middle 95% of the medians of 10,000 samples drawn from the storms
  (`scipy.stats.bootstrap`, `method="percentile"`);
- the median for the storms up to 2022-12-31 and for those after, separately.

**A difference matters from 10 points**, a tenth of the whole scale. The limits (90,
10 days, 7 days, 10 points) are judgements, set before looking.

## What would count as an answer

Read from the top; the first line that fits is the answer.

| | Result | Answer |
|---|---|---|
| 1 | The median is 10 or more, above zero in both periods, and the test gives less than 0.05 | **Yes**, storms start suddenly and fade slowly |
| 2 | The median is -10 or less, below zero in both periods, and the test gives less than 0.05 | **No, the other way round.** They build up and end quickly |
| 3 | The whole range is between -10 and 10 | **No**, both sides are about the same |
| 4 | Anything else | **Undecided** |

If there are fewer than 20 storms, the answer is undecided whatever the figures say.

**Reported beside it, deciding nothing:**

- the average strength on each day from 21 before the peak to 21 after it;
- how long a storm lasts: how many days before and after the peak that average is
  still at least halfway between 50 and the peak, without a break;
- on what share of the storms the week after was stronger than the week before;
- whether stronger peaks have stronger weeks after them (`scipy.stats.spearmanr`);
- the same answer for each of the two measures alone, for a storm from 85 and from
  95 instead of 90, and with the comparison with only the 13 weeks before.

## What the rules do on made-up days

Tried before this was written, with no real data: 500 made-up sets of each kind, as
long as the real one, with a slow growth and quieter weekends. The bootstrap had
2,000 samples there, and the number of storms was not checked.

| What was put in | Storms found, on average | Sudden | Builds up | The same | Undecided |
|---|---|---|---|---|---|
| No direction, quick changes | 70 | 0% | 0% | 91% | 9% |
| No direction, slow changes | 55 | 0% | 0% | 92% | 7% |
| Storms equal on both sides | 34 | 0% | 0% | 99% | 0% |
| Storms a little longer after the peak | 35 | 1% | 0% | 61% | 36% |
| Sudden, fading over about 4 days | 57 | 99% | 0% | 0% | 0% |
| Sudden, fading over about 10 days | 45 | 98% | 0% | 0% | 1% |
| Building up over about 10 days, ending at once | 45 | 0% | 98% | 0% | 1% |

(The shares are rounded down.) So the rules hardly ever invent a direction, and
they find a strong one. **They miss a small one**: "the same" means that the
difference is less than 10 points, and not that there is none.

## What no result here can show

- **Why a storm starts.** News would start one at once, but so could a crowd.
- **When the next one comes.** Every storm here is found by looking back, and its
  peak is known only when the days after it are over.
- **What happens within a day.** A storm that builds up over a few hours starts
  suddenly here.
- **Which way the price goes.**
- **Quiet storms, and long ones.** A day under 90 is not a peak, and what lasts for
  months is taken away in step 1.

## What comes after

If the answer is one of the first two lines, it becomes the project's first
conjecture: an exact statement about storms that have not happened yet, with rules
of its own, written and accepted before the first of them is counted.

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-31, as written above.

**After a review of the article, on the same day,** these figures were added. They
decide nothing, and the results above stay as they were.

- How strong the day before and the day after the peak are in the middle storm. The
  average curve looks as if a storm jumps to its peak in one day; in more than half
  of the storms the day before was already at least halfway.
- How many peaks are so close that their weeks share days, and the last day that
  could have been a peak.
