"""BTC_pulse data generation layer.

It owns:

- the SQLite databases: the per-file databases, the ``main_chain`` table in
  ``chain.db``, ``btc_amounts.db`` and ``btc_tx_size.db``
- the published JSON datasets, and the validated readers for them, one module
  per dataset
- verifying a day against the node, and rebuilding a dataset from the raw
  ``.dat`` files when the databases cannot be trusted
- the paths to the block files and databases, and the drive thermal guard
"""
