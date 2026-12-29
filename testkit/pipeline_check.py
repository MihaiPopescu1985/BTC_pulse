#!/usr/bin/env python3
"""
Run the load -> main chain -> daily aggregates -> JSON export pipeline on a
synthetic chain and compare with CHAIN_DIR/expected.json.

    python3 pipeline_check.py --crawl crawler/build/crawl CHAIN_DIR
        [--keep]           keep databases from a previous run (incremental test)
        [--crash-after N]  simulate a crash while processing the N-th database in
                           the amounts aggregation, then resume, and check the result
        [--awaiting N]     how many blocks should still lack their undo data

The expectations in expected.json are computed without running the pipeline at
all, so this compares an implementation against an independent answer rather
than against itself.
"""
import argparse, json, os, shutil, sys
from pathlib import Path
from types import SimpleNamespace


# The four pipeline steps, mapped onto the package.
class Datagen:
    def configure(self, work, chain_dir, crawl):
        (work / "db").mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(crawl).resolve(), work / "db" / "crawl")
        os.environ["DATAGEN_BLOCKS_DIR"] = str(Path(chain_dir).resolve() / "blocks")
        os.environ["DATAGEN_DATABASE_DIR"] = str(work / "db")
        from datagen import (amounts_database, block_files, chain_database, daily_amounts,
                             daily_coins, daily_fees, daily_tx_size, databases,
                             main_chain, shared_transactions, spending_databases, thermal_guard,
                             tx_size_database)
        thermal_guard.wait_until_cool = lambda **_: None   # no drive to protect
        self.d = SimpleNamespace(
            amounts_database=amounts_database, block_files=block_files,
            chain_database=chain_database, daily_amounts=daily_amounts,
            daily_coins=daily_coins, daily_fees=daily_fees, daily_tx_size=daily_tx_size,
            shared_transactions=shared_transactions, spending_databases=spending_databases, databases=databases, chain=main_chain, tx_size_database=tx_size_database)

    def load(self):       self.d.block_files.parse_pending(verbose=False)
    def main_chain(self):
        self.d.chain.rebuild(verbose=False)
        self.d.shared_transactions.settle(verbose=False)

    def aggregate(self):
        self.d.amounts_database.update(verbose=False)
        self.d.tx_size_database.update(verbose=False)
        self.d.spending_databases.update(verbose=False)

    def export(self, out):
        self.d.daily_amounts.publish(out / "daily_amounts.json")
        self.d.daily_tx_size.publish(out / "daily_tx_size.json")
        self.d.daily_fees.publish(out / "daily_fees.json")
        self.d.daily_coins.publish(out / "daily_coins.json")

    def awaiting(self): return sum(self.d.chain_database.awaiting_undo().values())

    def spent(self):
        """Every coin spent by the main chain, as the databases hold it."""
        rows = []
        for db in sorted(Path(os.environ["DATAGEN_DATABASE_DIR"]).glob("blk*.db")):
            with self.d.databases.open_read_only(db) as connection:
                rows += connection.execute(f"""
                    SELECT lower(hex(t.hash)), s.position, lower(hex(s.prev_tx_hash)), s.prev_position,
                           s.amount, lower(hex(s.script)), s.height, s.coinbase
                    FROM spent AS s JOIN tx AS t ON s.tx_id = t.id JOIN block AS b ON t.block_id = b.id
                    {self.d.databases.MAIN_CHAIN_JOIN}""", {"db_file": db.name}).fetchall()
        return sorted(map(list, rows))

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
def read_coins(out):
    return {r["date"]: [r["created"], r["spent"]] for r in json.load(open(out / "daily_coins.json"))}
def read_fees(out):
    """Back in satoshi, and satoshi per 1000 virtual bytes, as they are expected."""
    return {r["date"]: [round(r["fees"] * 1e8),
                        None if r["median_rate"] is None else round(r["median_rate"] * 1000, 3)]
            for r in json.load(open(out / "daily_fees.json"))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chain_dir"); ap.add_argument("--crawl", required=True)
    ap.add_argument("--keep", action="store_true"); ap.add_argument("--crash-after", type=int, default=0)
    ap.add_argument("--awaiting", type=int, default=0)
    a = ap.parse_args()
    under_test = Datagen()

    work = Path(a.chain_dir).resolve() / "work"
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
    # A block without its undo data has no fees yet, so its day must differ.
    fees_ok = (read_fees(work / "out") == exp["fees"]) == (a.awaiting == 0)
    print(f"{'OK  ' if fees_ok else 'FAIL'} daily_fees "
          f"{'leaves out what is awaited' if a.awaiting else 'matches expected'}")
    if not fees_ok: print("  got", read_fees(work / "out"), "\n  exp", exp["fees"])
    # The same goes for the coins of that block, created as well as spent.
    coins_ok = (read_coins(work / "out") == exp["coins"]) == (a.awaiting == 0)
    print(f"{'OK  ' if coins_ok else 'FAIL'} daily_coins "
          f"{'leaves out what is awaited' if a.awaiting else 'matches expected'}")
    if not coins_ok: print("  got", read_coins(work / "out"), "\n  exp", exp["coins"])
    # With undo data still to come the coins are fewer, but none may be wrong.
    awaiting, spent = under_test.awaiting(), under_test.spent()
    missing = [coin for coin in exp["spent"] if coin not in spent]
    spent_ok = (awaiting == a.awaiting and bool(missing) == bool(a.awaiting)
                and all(coin in exp["spent"] for coin in spent) and len(spent) + len(missing) == len(exp["spent"]))
    print(f"{'OK  ' if spent_ok else 'FAIL'} spent coins match expected: {len(spent)} of {len(exp['spent'])}, "
          f"{awaiting} blocks awaiting undo data")
    sys.exit(0 if sizes_ok and amounts_ok and fees_ok and coins_ok and spent_ok else 1)

if __name__ == "__main__":
    main()
