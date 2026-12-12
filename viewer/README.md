# viewer

The charts. Plain static files: no build step, no bundler, no transpiler, so the
same files that run from a local server are the ones a static host serves.

```bash
# from the workspace root, because the page reaches ../datasets/
python3 -m http.server 8000 --bind 127.0.0.1
# then open http://127.0.0.1:8000/viewer/
```

The document root has to be the workspace root. The page fetches
`../datasets/*.json` by relative path, so serving `viewer/` on its own leaves
the data outside the root and every chart empty.

Relative paths are the whole configuration. There is no base URL to set, which
is why the page works unchanged at a local root, at `/BTC_pulse/` on GitHub
Pages, or anywhere else it is mounted.

## Views

A view is a module in `views/`. It says what it is, loads what it needs, and
either builds one chart or declares itself an explorer and lets the series be
picked by hand.

| View | Reads | Shows |
|---|---|---|
| `price.js` | `datasets/daily_price.json` | candlesticks, moving averages over the close, volume below |
| `amounts.js` | `datasets/daily_amounts.json` | every output of every transaction, summed per day |
| `bands.js` | `datasets/daily_tx_size.json` | transactions per day by value band, stacked |
| `explore.js` | `statistics/out/features.csv` | any computed series, searchable, with the swing overlay |
| `raw.js` | the amounts and band datasets | the published numbers as individual series |

To add one: write the module, then name it in the `VIEWS` list in `app.js`.
Nothing else needs to change -- the tab row, the chrome and the series panel are
driven from what the module exports.

```js
export const id = "example";
export const label = "Example";          // the tab
export const title = "What this shows";
export const description = "A sentence for the sidebar.";

export async function load() { /* fetch and validate */ }
export function buildOption(data) { /* return an ECharts option */ }
```

An explorer view exports `explorer = true`, `defaultSelection` and
`seriesNames(payload)` instead of `buildOption`, and may add `hasSwings` or
`acceptsFile`.

## One view is not published yet

`explore.js` reads `statistics/out/features.csv`, which is computed rather than
published and is not committed. So that view works from a local server and is
empty on a static host, where the file does not exist. It stops being a special
case once those features are computed here instead of in Python.

The other four read only `datasets/`, which is committed, and work anywhere.

## Layout

```
index.html    the shell
style.css
app.js        views, tabs, selection, rendering
data.js       fetching, parsing and validating the files
charts.js     the pieces the explorer assembles charts from
views/        one module per view
lib/          ECharts 5.4.3, vendored
tests/
```

`data.js` and `charts.js` hold no reference to the document or to ECharts: they
take values and return values, which is what lets them be tested without a
browser.

## Tests

```bash
cd viewer && node --test tests/
```

No dependencies; `node --test` ships with Node. `package.json` is three lines
and exists only to tell Node that `.js` here means an ES module, which is what
the browser already assumes from `<script type="module">`. It is not a build
step and brings in nothing to install.

What the tests cover is the part that can be wrong quietly: CSV and JSON
parsing, which values count as missing, and the option builders -- that
candlesticks come out in ECharts' `[open, close, low, high]` order, that a
series which is not a price gets its own axis, that a swing runs from the right
pivot to the right pivot, and that the moving average's running sum agrees with
summing each window.

Rendering is not tested, because it needs a browser to mean anything. Open the
page.
