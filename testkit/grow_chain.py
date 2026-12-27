#!/usr/bin/env python3
"""
Append N new linked blocks to the newest blk*.dat (as after a node sync),
write the undo data of every block, and rewrite expected.json.

    python3 grow_chain.py CHAIN_DIR N
"""
import glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blockgen as bg

def main():
    d, n = sys.argv[1], int(sys.argv[2])
    blocks_dir = os.path.join(d, "blocks")
    exp = bg.expected_results(blocks_dir, confirmations=0)
    files = sorted(glob.glob(os.path.join(blocks_dir, "blk*.dat")))
    all_blocks = {bg.dsha(r[:80]): r for f in files for r in bg.read_blk(f)}
    tip = bytes.fromhex(exp["main_chain"][-1])[::-1]
    ts = int.from_bytes(all_blocks[tip][68:72], "little")
    prev, new = tip, []
    for k in range(n):
        ts += 7200
        raw, prev = bg.make_block(prev, ts, [bg.make_tx([5_000_000_000, 77_000_000 + k], 10**7 + k + ts)], 9000 + k + ts)
        new.append(raw)
    last = files[-1]
    bg.write_blk(last, bg.read_blk(last) + new)
    bg.write_undo_files(blocks_dir)
    e = bg.save_expected(blocks_dir, os.path.join(d, "expected.json"))
    print(f"appended {n} blocks to {os.path.basename(last)}; expected heights 0..{len(e['main_chain']) - 1}")

if __name__ == "__main__":
    main()
