#!/usr/bin/env python3
"""
Run the load -> main chain -> daily aggregates -> JSON export pipeline on a
synthetic chain and compare with CHAIN_DIR/expected.json.

    python3 pipeline_check.py --datagen --crawl crawler/build/crawl CHAIN_DIR
    python3 pipeline_check.py --module statistics/src/data/query.py --crawl ... CHAIN_DIR
        [--keep]           keep databases from a previous run (incremental test)
        [--crash-after N]  simulate a crash while processing the N-th database in
                           the amounts aggregation, then resume, and check the result

The expectations in expected.json are computed independently of both
implementations, so the same check applies to either. Each ADAPTER below maps
the four steps onto one implementation; nothing outside them knows which is
running.
"""
import argparse, importlib.util, json, os, shutil, sys
from pathlib import Path
from types import SimpleNamespace


# ---------------- ADAPTER: statistics/src/data/query.py ----------------
class QueryModule:
    def __init__(self, module_path):
        self.path = Path(module_path).resolve()

    def configure(self, work, chain_dir, crawl):
        spec = importlib.util.spec_from_file_location("module_under_test", self.path)
        q = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(self.path.parents[2]))   # for "from src.data import ..."
        spec.loader.exec_module(q)
        q.DAT_FILES = Path(chain_dir) / "blocks"
        q.DATABASE_FOLDER = work / "db"
        q.CRAWL_BIN = Path(crawl).resolve()
        q.BTC_AMOUNT_DB = work / "db/btc_amounts.db"
        q.CHAIN_DB = work / "db/chain.db"
        q.BTC_QUERY_CONFIG = work / "db/.btc_query_config"
        q.DATASETS_DIR = work / "out"
        q.DEFAULT_DAY_PARSE_CONFIG = {
            "last_day_amount_db_parse": str(work / "db/blk00000.db"),
            "last_day_amount_datetime_parse": 0,
            "last_dat_file_parsed": str(Path(chain_dir) / "blocks/blk00000.dat")}
        if hasattr(q, "read_ssd_temperature"):
            q.read_ssd_temperature = lambda: None       # no thermal guard in tests
        self.q = q

    def load(self):       self.q.parse_dat_file(verbose=False)
    def main_chain(self): self.q.build_main_chain(verbose=False)
    def aggregate(self):  self.q.get_day_btc_amount(verbose=False)

    def export(self, out):
        self.q.export_daily_tx_sizes(out / "daily_tx_size.json")
        self.q.export_days_amount(self.q.BTC_AMOUNT_DB, out / "daily_amounts.json")

    def break_on_call(self, number):
        """Make the number-th database read raise, as an interrupted run would."""
        real, calls = self.q.connect_readonly, {"n": 0}
        def flaky(db):
            calls["n"] += 1
            if calls["n"] == number: raise KeyboardInterrupt("simulated crash")
            return real(db)
        self.q.connect_readonly = flaky
        return lambda: setattr(self.q, "connect_readonly", real)


# ---------------- ADAPTER: the datagen package ----------------
class Datagen:
    def configure(self, work, chain_dir, crawl):
        (work / "db").mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(crawl).resolve(), work / "db" / "crawl")
        os.environ["DATAGEN_BLOCKS_DIR"] = str(Path(chain_dir).resolve() / "blocks")
        os.environ["DATAGEN_DATABASE_DIR"] = str(work / "db")
        from datagen import (amounts_database, block_files, daily_amounts,
                             daily_tx_size, databases, main_chain, thermal_guard,
                             tx_size_database)
        thermal_guard.wait_until_cool = lambda **_: None   # no drive to protect
        self.d = SimpleNamespace(
            amounts_database=amounts_database, block_files=block_files,
            daily_amounts=daily_amounts, daily_tx_size=daily_tx_size,
            databases=databases, chain=main_chain, tx_size_database=tx_size_database)

    def load(self):       self.d.block_files.parse_pending(verbose=False)
    def main_chain(self): self.d.chain.rebuild(verbose=False)

    def aggregate(self):
        self.d.amounts_database.update(verbose=False)
        self.d.tx_size_database.update(verbose=False)

    def export(self, out):
        self.d.daily_amounts.publish(out / "daily_amounts.json")
        self.d.daily_tx_size.publish(out / "daily_tx_size.json")

    def break_on_call(self, number):
        databases = self.d.databases
        real, calls = databases.open_read_only, {"n": 0}
        def flaky(db):
            calls["n"] += 1
            if calls["n"] == number: raise KeyboardInterrupt("simulated crash")
            return real(db)
        databases.open_read_only = flaky
        return lambda: setattr(databases, "open_read_only", real)
# ---------------------------------------------------------------------------


def read_sizes(out):   return {r[0]: r[1:] for r in json.load(open(out / "daily_tx_size.json"))[1:]}
def read_amounts(out): return json.load(open(out / "daily_amounts.json"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chain_dir"); ap.add_argument("--crawl", required=True)
    ap.add_argument("--module", help="path to query.py")
    ap.add_argument("--datagen", action="store_true", help="check the datagen package")
    ap.add_argument("--keep", action="store_true"); ap.add_argument("--crash-after", type=int, default=0)
    a = ap.parse_args()
    if bool(a.module) == a.datagen:
        ap.error("pass either --module PATH or --datagen")
    under_test = Datagen() if a.datagen else QueryModule(a.module)

    work = Path(a.chain_dir).resolve() / ("datagen_work" if a.datagen else "work")
    if not a.keep and work.exists(): shutil.rmtree(work)
    (work / "db").mkdir(parents=True, exist_ok=True); (work / "out").mkdir(exist_ok=True)
    if not a.keep: (work / "out" / "daily_tx_size.json").unlink(missing_ok=True)

    under_test.configure(work, a.chain_dir, a.crawl)

    under_test.load(); under_test.main_chain()
    if a.crash_after:
        restore = under_test.break_on_call(a.crash_after)
        try: under_test.aggregate()
        except KeyboardInterrupt: print(f"simulated crash during database #{a.crash_after}; resuming")
        restore()
    under_test.aggregate(); under_test.export(work / "out")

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
