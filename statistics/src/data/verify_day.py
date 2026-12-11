#!/usr/bin/env python3
"""
Independent check of one UTC day's totals, using ONLY the Bitcoin node (RPC),
not crawl and not the SQLite databases.

For every main-chain block whose timestamp falls on the given UTC day, sums all
outputs of all transactions (coinbase included) - the same definition as
daily_amounts - and buckets each transaction like daily_tx_size.

Usage:
    python3 src/data/verify_day.py 2009-01-24 --datadir /media/mihai/Expansion/bitcoin-data
"""
import argparse
import base64
import http.client
import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.util.obsolete import obsolete_module

obsolete_module("datagen.node_day")

LOW = [0, 100_000, 1_000_000, 10_000_000, 100_000_000, 1_000_000_000,
       10_000_000_000, 100_000_000_000]
LABELS = ["0-0.001", "0.001-0.01", "0.01-0.1", "0.1-1", "1-10", "10-100",
          "100-1000", "1000+"]
MARGIN = 3 * 3600   # block timestamps may be ~2h off from the real time


class RPC:
    def __init__(self, cookie, host="127.0.0.1", port=8332):
        user, pw = Path(cookie).read_text().strip().split(":", 1)
        self.headers = {"Content-Type": "application/json", "Authorization":
                        "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}
        self.conn = http.client.HTTPConnection(host, port, timeout=600)

    def batch(self, method, params_list):
        body = json.dumps([{"jsonrpc": "1.0", "id": i, "method": method, "params": p}
                           for i, p in enumerate(params_list)])
        self.conn.request("POST", "/", body, self.headers)
        resp = self.conn.getresponse()
        data = json.loads(resp.read(), parse_float=Decimal)
        out = [None] * len(params_list)
        for item in data:
            if item.get("error"):
                raise RuntimeError(item["error"])
            out[item["id"]] = item["result"]
        return out

    def call(self, method, *params):
        return self.batch(method, [list(params)])[0]


def header_time(rpc, height):
    h = rpc.call("getblockhash", height)
    return rpc.call("getblockheader", h)["time"]


def first_height_at_or_after(rpc, t, tip):
    """Binary search on header time (approximate: times are not monotonic)."""
    lo, hi = 0, tip
    while lo < hi:
        mid = (lo + hi) // 2
        if header_time(rpc, mid) < t:
            lo = mid + 1
        else:
            hi = mid
    return lo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("day", help="UTC day, YYYY-MM-DD")
    ap.add_argument("--datadir", default="/media/mihai/Expansion/bitcoin-data")
    ap.add_argument("--port", type=int, default=8332)
    args = ap.parse_args()

    day_start = int(datetime.strptime(args.day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
    day_end = day_start + 86400
    rpc = RPC(Path(args.datadir) / ".cookie", port=args.port)

    tip = rpc.call("getblockcount")
    lo = max(0, first_height_at_or_after(rpc, day_start - MARGIN, tip) - 50)
    hi = min(tip, first_height_at_or_after(rpc, day_end + MARGIN, tip) + 50)

    hashes = rpc.batch("getblockhash", [[h] for h in range(lo, hi + 1)])
    times = [hdr["time"] for hdr in rpc.batch("getblockheader", [[h] for h in hashes])]
    total, blocks, txs = 0, 0, 0
    buckets = [0] * 8
    # One full block per request, and only blocks of the requested day: a recent
    # block decoded to JSON is tens of MB, and many at once can exhaust the RAM.
    for block_hash, block_time in zip(hashes, times):
        if not (day_start <= block_time < day_end):
            continue
        block = rpc.call("getblock", block_hash, 2)
        blocks += 1
        for tx in block["tx"]:
            tx_total = sum(int(v["value"] * 100_000_000) for v in tx["vout"])
            total += tx_total
            txs += 1
            buckets[max(k for k in range(8) if tx_total >= LOW[k])] += 1
        del block

    print(f"UTC day {args.day}  (scanned heights {lo}..{hi})")
    print(f"blocks: {blocks}   transactions: {txs}")
    print(f"total outputs: {Decimal(total) / 100_000_000} BTC")
    print("tx size buckets (BTC): " + ", ".join(f"{l}: {c}" for l, c in zip(LABELS, buckets)))


if __name__ == "__main__":
    main()
