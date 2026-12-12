Active workflow, two steps from the published prices:

- derive the candlestick features and forward outcomes:
  `python candles_btc_features.py --input ../datasets/daily_price.json --input-fmt json --output out.csv`
- find the intervals most like a chosen one:
  `python candlestick_research_tool_v4.py --input out.csv --key-col timestamp --start 2026-11-18 --end 2026-11-22 --standardize --metric euclidean --min-sim 0.50 --out-dir research_out_v4`

The first step needs nothing but the price dataset: `date`, `open`, `high`,
`low` and `close` are the whole input, and it works out its own candle geometry.

`--start`/`--end` select the query window, so they must fall inside the range
`out.csv` covers. `--key-col` is `timestamp` because that is what the published
price records call the day, and the first step carries the name through.

`--min-sim 0.50` is deliberately strict. An empty report means nothing in the
history resembled the query window closely enough, which is an answer; lower the
threshold to see weaker matches rather than treating the empty report as a
fault.

The same two steps are wired up as the `Strategies - candles similarities`
button in `simple-runner.yml`.

Only `candles_btc_features.py` and `candlestick_research_tool_v4.py` are
current. Older versioned research scripts were removed.
