"""
Shared helpers for the BTC_pulse test kit.

- Build structurally valid Bitcoin blocks and transactions (legacy format) with
  real double-SHA256 header hashes and real prev_hash links.
- Write them as blk*.dat files obfuscated exactly like Bitcoin Core 28+
  (XOR with the 8-byte key from blocks/xor.dat), plus raw zero padding.
- Read blk*.dat files back and compute the EXPECTED daily results
  independently of crawl and of the SQLite pipeline: main chain = longest chain
  from genesis, minus the newest `confirmations` blocks; days are UTC.
"""
import calendar
import datetime as dt
import glob
import hashlib
import json
import os
import struct

MAGIC = bytes([0xF9, 0xBE, 0xB4, 0xD9])
DEFAULT_KEY = bytes.fromhex("92790676bfcf3f03")
LOW = [0, 100_000, 1_000_000, 10_000_000, 100_000_000, 1_000_000_000,
       10_000_000_000, 100_000_000_000]          # TX_SIZE_BUCKETS lower bounds (satoshi)

# Real mainnet blocks 0 and 1 (raw, without magic/size)
GENESIS_RAW = bytes.fromhex(
    "0100000000000000000000000000000000000000000000000000000000000000000000003ba3edfd7a7b12b27ac72c3e67768f617fc81bc3888a51323a9fb8aa4b1e5e4a29ab5f49ffff001d1dac2b7c"
    "0101000000010000000000000000000000000000000000000000000000000000000000000000ffffffff4d04ffff001d0104455468652054696d65732030332f4a616e2f32303039204368616e63656c6c6f72206f6e206272696e6b206f66207365636f6e64206261696c6f757420666f722062616e6b73ffffffff0100f2052a01000000434104678afdb0fe5548271967f1a67130b7105cd6a828e03909a67962e0ea1f61deb649f6bc3f4cef38c4f35504e51ec112de5c384df7ba0b8d578a4c702b6bf11d5fac00000000")
BLOCK1_RAW = bytes.fromhex(
    "010000006fe28c0ab6f1b372c1a6a246ae63f74f931e8365e15a089c68d6190000000000982051fd1e4ba744bbbe680e1fee14677ba1a3c3540bf7b1cdb606e857233e0e61bc6649ffff001d01e36299"
    "0101000000010000000000000000000000000000000000000000000000000000000000000000ffffffff0704ffff001d0104ffffffff0100f2052a0100000043410496b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52da7589379515d4e0a604f8141781e62294721166bf621e73a82cbf2342c858eeac00000000")
GENESIS_HASH = "000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f"
BLOCK1_HASH = "00000000839a8e6886ab5951d76f411475428afc90947ee320161bbf18eb6048"


def dsha(data):
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def display_hash(header80):
    """Block hash as bitcoind/RPC prints it (reversed hex)."""
    return dsha(header80)[::-1].hex()


def varint(n):
    if n < 253:
        return bytes([n])
    if n <= 0xFFFF:
        return bytes([253]) + struct.pack("<H", n)
    if n <= 0xFFFFFFFF:
        return bytes([254]) + struct.pack("<I", n)
    return bytes([255]) + struct.pack("<Q", n)


def read_varint(b, i):
    x = b[i]
    if x < 253:
        return x, i + 1
    if x == 253:
        return struct.unpack("<H", b[i + 1:i + 3])[0], i + 3
    if x == 254:
        return struct.unpack("<I", b[i + 1:i + 5])[0], i + 5
    return struct.unpack("<Q", b[i + 1:i + 9])[0], i + 9


def make_tx(output_amounts, salt):
    """Legacy transaction with one input (salt makes the txid unique)."""
    tx = struct.pack("<I", 1) + varint(1)
    tx += salt.to_bytes(32, "little") + struct.pack("<I", 0)
    tx += varint(1) + bytes([0x51]) + struct.pack("<I", 0xFFFFFFFF)
    tx += varint(len(output_amounts))
    for amount in output_amounts:
        script = bytes([0x76, 0xA9, 0x14]) + bytes(20) + bytes([0x88, 0xAC])
        tx += struct.pack("<Q", amount) + varint(len(script)) + script
    return tx + struct.pack("<I", 0)


def make_block(prev_hash_internal, timestamp, txs, nonce):
    """Returns (raw block without magic/size, internal-order hash)."""
    header = (struct.pack("<I", 1) + prev_hash_internal + bytes(32)
              + struct.pack("<I", timestamp) + struct.pack("<I", 0x1d00ffff)
              + struct.pack("<I", nonce))
    return header + varint(len(txs)) + b"".join(txs), dsha(header)


def frame(raw):
    return MAGIC + struct.pack("<I", len(raw)) + raw


def xor(data, key=DEFAULT_KEY):
    return bytes(c ^ key[i % len(key)] for i, c in enumerate(data))


def write_blk(path, raw_blocks, key=DEFAULT_KEY, padding=1024, obfuscate_padding=False):
    """Write framed blocks; padding = preallocated zeros (raw on disk, like Core)."""
    data = b"".join(frame(r) for r in raw_blocks)
    if obfuscate_padding:
        out = xor(data + bytes(padding), key) if key else data + bytes(padding)
    else:
        out = (xor(data, key) if key else data) + bytes(padding)
    with open(path, "wb") as f:
        f.write(out)


def write_key(blocks_dir, key=DEFAULT_KEY):
    with open(os.path.join(blocks_dir, "xor.dat"), "wb") as f:
        f.write(key)


def read_blk(path, key=DEFAULT_KEY):
    """Raw blocks (without magic/size) stored in one blk file."""
    raw = open(path, "rb").read().rstrip(b"\0")
    data = xor(raw, key) if key else raw
    blocks, i = [], 0
    while i + 8 <= len(data) and data[i:i + 4] == MAGIC:
        n = struct.unpack("<I", data[i + 4:i + 8])[0]
        blocks.append(data[i + 8:i + 8 + n])
        i += 8 + n
    return blocks


def utc_day(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d")


def utc_ts(year, month, day, hour=0, minute=0, second=0):
    return calendar.timegm((year, month, day, hour, minute, second, 0, 0, 0))


def tx_totals(raw_block):
    """Output totals (satoshi) of each transaction in a legacy-format block."""
    ntx, i = read_varint(raw_block, 80)
    totals = []
    for _ in range(ntx):
        i += 4
        nin, i = read_varint(raw_block, i)
        for _ in range(nin):
            i += 36
            sl, i = read_varint(raw_block, i)
            i += sl + 4
        nout, i = read_varint(raw_block, i)
        total = 0
        for _ in range(nout):
            total += struct.unpack("<Q", raw_block[i:i + 8])[0]
            i += 8
            pl, i = read_varint(raw_block, i)
            i += pl
        i += 4
        totals.append(total)
    return totals


def expected_results(blocks_dir, confirmations=6, key=DEFAULT_KEY):
    """Independent expectation: main chain from prev links, UTC days."""
    blocks = {}
    for path in sorted(glob.glob(os.path.join(blocks_dir, "blk*.dat"))):
        for raw in read_blk(path, key):
            blocks.setdefault(dsha(raw[:80]), raw)
    parent = {h: b[4:36] for h, b in blocks.items()}
    height = {}
    for h in blocks:
        path, x = [], h
        while x not in height and x in parent and parent[x] != bytes(32):
            path.append(x)
            x = parent[x]
        if x not in height:
            height[x] = 0 if parent.get(x) == bytes(32) else None
        for y in reversed(path):
            height[y] = None if height[parent[y]] is None else height[parent[y]] + 1
    connected = {h: v for h, v in height.items() if v is not None}
    tip = max(connected, key=lambda h: (connected[h], ""))
    chain, h = [], tip
    while True:
        chain.append(h)
        if parent[h] == bytes(32):
            break
        h = parent[h]
    chain = chain[::-1]
    chain = chain[:max(0, len(chain) - confirmations)]
    sizes, amounts = {}, {}
    for h in chain:
        b = blocks[h]
        day = utc_day(struct.unpack("<I", b[68:72])[0])
        row = sizes.setdefault(day, [0] * 8)
        for total in tx_totals(b):
            row[max(k for k in range(8) if total >= LOW[k])] += 1
            amounts[day] = amounts.get(day, 0) + total
    return {
        "main_chain": [h[::-1].hex() for h in chain],
        "sizes": sizes,
        "amounts_satoshi": amounts,
        "amounts": {d: a / 100_000_000 for d, a in amounts.items()},
    }


def save_expected(blocks_dir, out_path, confirmations=6):
    exp = expected_results(blocks_dir, confirmations)
    with open(out_path, "w") as f:
        json.dump(exp, f, indent=1)
    return exp
