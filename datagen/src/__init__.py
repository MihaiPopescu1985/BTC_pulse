"""BTC_pulse data generation layer.

Sits between the crawler, which extracts raw blocks, and the analysis layer,
which consumes datasets. It owns:

- syncing the SQLite databases with the chain: the per-file databases, the
  ``main_chain`` table in ``chain.db``, and ``btc_amounts.db``
- producing and updating the published JSON datasets in ``datagen/data``
- the validated readers for those datasets, so nothing above this layer parses
  them by hand
- verifying a day against the node, and rebuilding from the raw ``.dat`` files
  when the databases cannot be trusted
- the paths to the block files and databases, and the drive thermal guard

It does not own anything under ``statistics/out``: features, models, signals and
dashboards are the analysis layer's, and nothing here imports from them.

Nothing is re-exported at package level on purpose. Import the module that owns
the dataset and call through it, so that a call site reads as a sentence:

    from datagen import daily_price

    frame = daily_price.load()
    closes = daily_price.load_close()

That keeps what depends on what visible, and keeps the module name from being
repeated inside every function name it holds.
"""

__version__ = "0.1.0"
