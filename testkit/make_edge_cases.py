#!/usr/bin/env python3
"""
Edge-case blk files for crawl, each in its own folder OUT_DIR/<case>/blk00000.dat
(+ xor.dat unless the case is unobfuscated). cases.json lists the expected exit code.

Cases: full, raw_padding (Core's real case), obf_padding, plain_padding (no xor.dat),
truncated (cut mid-block; the parser currently does NOT detect this, exit 0),
garbage (random bytes after the last block, must fail), real_blocks (mainnet blocks 0 and 1).
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blockgen as bg

def main():
    out = sys.argv[1]
    b0, _ = bg.make_block(bytes(32), bg.utc_ts(2013, 3, 15, 12), [bg.make_tx([50_000], 1), bg.make_tx([250_000], 2)], 0)
    b1, _ = bg.make_block(bg.dsha(b0[:80]), bg.utc_ts(2013, 3, 16, 12), [bg.make_tx([5_000_000], 3)], 1)
    framed = bg.frame(b0) + bg.frame(b1)
    rng = __import__("random").Random(1)
    cases = {
        "full":          (bg.xor(framed), True, 0),
        "raw_padding":   (bg.xor(framed) + bytes(100_000), True, 0),
        "obf_padding":   (bg.xor(framed + bytes(100_000)), True, 0),
        "plain_padding": (framed + bytes(100_000), False, 0),
        "truncated":     (bg.xor(framed[:-20]), True, 0),
        "garbage":       (bg.xor(framed) + bytes(rng.randrange(256) for _ in range(5000)), True, 1),
        "real_blocks":   (bg.xor(bg.frame(bg.GENESIS_RAW) + bg.frame(bg.BLOCK1_RAW)) + bytes(4096), True, 0),
    }
    expected = {}
    for name, (data, with_key, code) in cases.items():
        d = os.path.join(out, name); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "blk00000.dat"), "wb").write(data)
        if with_key: bg.write_key(d)
        expected[name] = code
    json.dump(expected, open(os.path.join(out, "cases.json"), "w"), indent=1)
    print("cases:", ", ".join(expected))

if __name__ == "__main__":
    main()
