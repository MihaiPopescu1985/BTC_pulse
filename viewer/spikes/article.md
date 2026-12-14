# Bitcoin's transactions got small

On 17 August 2017, the day this price series begins, `=share(0-0.001 BTC, 2017-08-17)`
of Bitcoin transactions moved less than a thousandth of a coin. On
`=day(2026-12-12)` the same band held `=share(0-0.001 BTC, 2026-12-12)` of them.
That is the largest change in the shape of Bitcoin's traffic that this dataset
records, and it happened while the price went from `=close(2017-08-17)` to
`=close(2026-12-12)`.

Each transaction is counted once, in the band its **total output value** falls
into, on the UTC day of the block that holds it. Only main-chain blocks count.
So this is a census of transactions, not of coins: a single transaction moving
a thousand bitcoin is one row in the last band, not a thousand rows anywhere.

```chart
{
  "series": "bands",
  "title": "Share of transactions by value band",
  "subtitle": "Percent of main-chain transactions per UTC day, in order from 0–0.001 BTC to 1000+ BTC",
  "from": "2017-08-17"
}
```

## What this does and does not say

The smallest band growing does not mean people are sending less money. It means
more of the *transactions* are small, which is a statement about count, not
about value. The two can move in opposite directions, and here they do: on
`=day(2026-12-12)` the chain carried `=transactions(2026-12-12)` transactions,
most of them under a thousandth of a coin, while the amounts series for the
same day is dominated by a handful of large ones.

> A share is a ratio, and a ratio can move because its numerator moved or
> because its denominator did. Saying which requires looking at both.

Price over the same period, for the comparison the eye wants to make anyway:

```chart
{
  "series": "price",
  "title": "Daily close",
  "subtitle": "US dollars per bitcoin, UTC days, log scale",
  "from": "2017-08-17",
  "scale": "log"
}
```

## Checking any of this

Every number above is computed from the published datasets when the page is
read, not typed in. [The bands chart with this period already
set](../index.html?from=2017-08-17&to=2026-12-12&charts=bands) opens in the
dashboard, and a snapshot link would pin the data to one commit so the figure
never moves under the text.

| Band | Share on 2017-08-17 | Share on 2026-12-12 |
|---|---|---|
| 0-0.001 BTC | `=share(0-0.001 BTC, 2017-08-17)` | `=share(0-0.001 BTC, 2026-12-12)` |
| 0.001-0.01 BTC | `=share(0.001-0.01 BTC, 2017-08-17)` | `=share(0.001-0.01 BTC, 2026-12-12)` |
| 1-10 BTC | `=share(1-10 BTC, 2017-08-17)` | `=share(1-10 BTC, 2026-12-12)` |
| 1000+ BTC | `=share(1000+ BTC, 2017-08-17)` | `=share(1000+ BTC, 2026-12-12)` |
