#!/usr/bin/env python3
"""
Run crawl on the edge cases and on the real mainnet blocks 0 and 1.

    python3 check_crawl.py PATH/TO/crawl CASES_DIR

Checks exit codes, that stats output is valid JSON, that the block hash crawl
computes equals the RPC hash, (sql mode) that block 1's prev_hash is genesis, and
that every mode fails when its output cannot be written.
"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blockgen as bg

def run(crawl, path, mode):
    return subprocess.run([crawl, path, mode], capture_output=True, text=True)

def main():
    crawl, cases_dir = sys.argv[1], sys.argv[2]
    expected = json.load(open(os.path.join(cases_dir, "cases.json")))
    ok = True
    for name, code in expected.items():
        p = run(crawl, os.path.join(cases_dir, name, "blk00000.dat"), "stats")
        good = p.returncode == code
        if good and code == 0:
            try: json.loads(p.stdout)
            except ValueError: good = False
        print(f"{'OK  ' if good else 'FAIL'} {name:14} exit {p.returncode} (expected {code})")
        ok &= good
    real = os.path.join(cases_dir, "real_blocks", "blk00000.dat")
    stats = run(crawl, real, "stats").stdout
    good = bg.GENESIS_HASH in stats and bg.BLOCK1_HASH in stats
    print(f"{'OK  ' if good else 'FAIL'} block hashes match RPC (genesis, block 1)"); ok &= good
    sql = run(crawl, real, "sql").stdout.upper()
    good = f"X'{bg.BLOCK1_HASH.upper()}', X'{bg.GENESIS_HASH.upper()}'" in sql
    print(f"{'OK  ' if good else 'FAIL'} sql: prev_hash of block 1 == genesis hash"); ok &= good
    for mode in ("sql", "debug", "stats"):
        with open("/dev/full", "wb") as full_disk:
            p = subprocess.run([crawl, real, mode], stdout=full_disk, stderr=subprocess.DEVNULL)
        good = p.returncode == 1
        print(f"{'OK  ' if good else 'FAIL'} {mode}: a full disk is an error, exit {p.returncode}"); ok &= good
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
