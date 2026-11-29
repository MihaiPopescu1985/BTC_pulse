#!/usr/bin/env python3
"""
Run the load -> main chain -> daily aggregates -> JSON export pipeline on a
synthetic chain and compare with CHAIN_DIR/expected.json.

    python3 pipeline_check.py --module statistics/src/data/query.py --crawl crawler/build/crawl CHAIN_DIR
        [--keep]           keep databases from a previous run (incremental test)
        [--crash-after N]  simulate a crash while processing the N-th database in
                           get_day_btc_amount, then resume, and check the result

The ADAPTER section maps the steps to the module's functions. It targets today's
query.py; when the code moves to datagen, only the adapter needs to change.
"""
import argparse, importlib.util, json, os, shutil, sys
from pathlib import Path

# ---------------- ADAPTER: change this when functions move ----------------
def configure(q, work, chain_dir, crawl):
    q.DAT_FILES = Path(chain_dir) / "blocks"
    q.DATABASE_FOLDER = work / "db"
    q.CRAWL_BIN = Path(crawl).resolve()
    q.BTC_AMOUNT_DB = work / "db/btc_amounts.db"
    q.CHAIN_DB = work / "db/chain.db"
    q.BTC_QUERY_CONFIG = work / "db/.btc_query_config"
    q.STATISTICS_DATA_DIR = work / "out"
    q.DEFAULT_DAY_PARSE_CONFIG = {"last_day_amount_db_parse": str(work / "db/blk00000.db"),
                                  "last_day_amount_datetime_parse": 0,
                                  "last_dat_file_parsed": str(Path(chain_dir) / "blocks/blk00000.dat")}

def load(q):            q.parse_dat_file(verbose=False)
def main_chain(q):      q.build_main_chain(verbose=False)
def amounts(q):         q.get_day_btc_amount(verbose=False)
def export(q, out):
    q.export_daily_tx_sizes(out / "daily_tx_size.json")
    q.export_days_amount(q.BTC_AMOUNT_DB, out / "daily_amounts.json")
def read_sizes(out):    return {r[0]: r[1:] for r in json.load(open(out / "daily_tx_size.json"))[1:]}
def read_amounts(out):  return json.load(open(out / "daily_amounts.json"))
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chain_dir"); ap.add_argument("--module", required=True); ap.add_argument("--crawl", required=True)
    ap.add_argument("--keep", action="store_true"); ap.add_argument("--crash-after", type=int, default=0)
    a = ap.parse_args()
    work = Path(a.chain_dir).resolve() / "work"
    if not a.keep and work.exists(): shutil.rmtree(work)
    (work / "db").mkdir(parents=True, exist_ok=True); (work / "out").mkdir(exist_ok=True)
    if not a.keep: (work / "out" / "daily_tx_size.json").unlink(missing_ok=True)

    spec = importlib.util.spec_from_file_location("module_under_test", a.module)
    q = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(a.module).resolve().parents[2]))   # for "from src.data import ..."
    spec.loader.exec_module(q)
    configure(q, work, a.chain_dir, a.crawl)
    if hasattr(q, "read_ssd_temperature"): q.read_ssd_temperature = lambda: None   # no thermal guard in tests

    load(q); main_chain(q)
    if a.crash_after:
        real, calls = q.connect_readonly, {"n": 0}
        def flaky(db):
            calls["n"] += 1
            if calls["n"] == a.crash_after: raise KeyboardInterrupt("simulated crash")
            return real(db)
        q.connect_readonly = flaky
        try: amounts(q)
        except KeyboardInterrupt: print(f"simulated crash during database #{a.crash_after}; resuming")
        q.connect_readonly = real
    amounts(q); export(q, work / "out")

    exp = json.load(open(Path(a.chain_dir) / "expected.json"))
    sizes_ok = read_sizes(work / "out") == exp["sizes"]
    got = {k: round(v, 8) for k, v in read_amounts(work / "out").items()}
    amounts_ok = got == {k: round(v, 8) for k, v in exp["amounts"].items()}
    print(f"{'OK  ' if sizes_ok else 'FAIL'} daily_tx_size matches expected")
    print(f"{'OK  ' if amounts_ok else 'FAIL'} daily_amounts matches expected")
    if not amounts_ok: print("  got", got, "\n  exp", exp["amounts"])
    sys.exit(0 if sizes_ok and amounts_ok else 1)

if __name__ == "__main__":
    main()
