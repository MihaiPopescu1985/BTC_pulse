#!/usr/bin/env python3
"""
Generate a synthetic, linked chain as obfuscated blk*.dat files + expected.json.

    python3 make_chain.py OUT_DIR [--blocks 60] [--files 3] [--orphan] [--duplicate]
                                  [--out-of-order] [--shuffle] [--midnight] [--late-undo N]
                                  [--seed 7]

Creates OUT_DIR/blocks/{blk00000.dat..., rev00000.dat..., xor.dat} and OUT_DIR/expected.json
(main chain hashes, daily tx size buckets, daily amounts; UTC; minus 6 confirmations).
"""
import argparse, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blockgen as bg

AMOUNTS = [0, 50_000, 250_000, 5_000_000, 40_000_000, 300_000_000, 2_000_000_000, 20_000_000_000]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--blocks", type=int, default=60)
    ap.add_argument("--files", type=int, default=3)
    ap.add_argument("--orphan", action="store_true", help="stale block competing with height 20: its payments, one more and a 5000 BTC tx, stored first")
    ap.add_argument("--duplicate", action="store_true", help="store main block 30 a second time in the last file")
    ap.add_argument("--out-of-order", action="store_true", help="store block 40 in a later file than its children")
    ap.add_argument("--shuffle", action="store_true", help="shuffle blocks inside each file (download order)")
    ap.add_argument("--midnight", action="store_true", help="give block 12 a timestamp of exactly 00:00:00 UTC")
    ap.add_argument("--late-undo", type=int, default=0, help="leave the last N undo records out of the first rev file")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    random.seed(a.seed)
    blocks_dir = os.path.join(a.out, "blocks"); os.makedirs(blocks_dir, exist_ok=True)
    t0 = bg.utc_ts(2013, 3, 15, 0, 30)
    main_raw, main_txs, prev, salt = [], [], bytes(32), 0
    for h in range(a.blocks):
        ts = t0 + h * 7200 - (1200 if h % 7 == 3 else 0)          # some non-monotonic timestamps
        if a.midnight and h == 12:
            ts = t0 + h * 7200 - 1800                               # exactly 00:00:00 UTC
        outs = [[5_000_000_000]] + [[random.choice(AMOUNTS) for _ in range(random.randint(1, 3))]
                                    for _ in range(random.randint(0, 4))]
        if h == 0:
            outs = outs[:1]      # the genesis block spends nothing, and never gets undo data
        txs = []
        for o in outs:
            salt += 1; txs.append(bg.make_tx(o, salt))
        raw, prev = bg.make_block(prev, ts, txs, h)
        main_raw.append(raw); main_txs.append(txs)
    orphans = []
    if a.orphan:
        salt += 2
        orphan, _ = bg.make_block(bg.dsha(main_raw[19][:80]), int.from_bytes(main_raw[20][68:72], "little") + 60,
                                  [bg.make_tx([500_000_000_000], salt - 1), bg.make_tx([1_000], salt)]
                                  + main_txs[20][1:], 999)
        orphans.append(orphan)
    per = -(-a.blocks // a.files)
    files = [main_raw[i * per:(i + 1) * per] for i in range(a.files)]
    if a.out_of_order and a.blocks > 41:
        moved = main_raw[40]
        for f in files:
            if moved in f: f.remove(moved)
        files[-1].insert(0, moved)
    if a.duplicate and a.blocks > 31:
        files[-1].insert(0, main_raw[30])
    for f in files:
        # Both in one file, which is how a node that sees them both stores them.
        if main_raw[20] in f: f[:0] = orphans
    if a.shuffle:
        for f in files: random.shuffle(f)
    for i, f in enumerate(files):
        bg.write_blk(os.path.join(blocks_dir, f"blk{i:05d}.dat"), f)
    bg.write_key(blocks_dir)
    bg.write_undo_files(blocks_dir, missing=a.late_undo)
    exp = bg.save_expected(blocks_dir, os.path.join(a.out, "expected.json"))
    print(f"{a.blocks} main blocks in {a.files} files; expected main chain heights 0..{len(exp['main_chain']) - 1}")

if __name__ == "__main__":
    main()
