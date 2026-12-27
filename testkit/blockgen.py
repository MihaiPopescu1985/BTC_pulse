"""
Shared helpers for the BTC_pulse test kit.

- Build structurally valid Bitcoin blocks and transactions (legacy format) with
  real double-SHA256 header hashes and real prev_hash links.
- Write them as blk*.dat files obfuscated exactly like Bitcoin Core 28+
  (XOR with the 8-byte key from blocks/xor.dat), plus raw zero padding.
- Write the rev*.dat files beside them, with the coins the blocks spent.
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
import statistics
import struct
from decimal import ROUND_HALF_UP, Decimal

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


def transactions(raw_block):
    """(txid, [(previous txid, position)], output amounts, size) of each legacy transaction."""
    ntx, i = read_varint(raw_block, 80)
    found = []
    for _ in range(ntx):
        start = i
        i += 4
        nin, i = read_varint(raw_block, i)
        inputs = []
        for _ in range(nin):
            inputs.append((raw_block[i:i + 32], struct.unpack("<I", raw_block[i + 32:i + 36])[0]))
            i += 36
            sl, i = read_varint(raw_block, i)
            i += sl + 4
        nout, i = read_varint(raw_block, i)
        outputs = []
        for _ in range(nout):
            outputs.append(struct.unpack("<Q", raw_block[i:i + 8])[0])
            i += 8
            pl, i = read_varint(raw_block, i)
            i += pl
        i += 4
        found.append((dsha(raw_block[start:i]), inputs, outputs, i - start))
    return found


def tx_outputs(raw_block):
    """The amounts (satoshi) each transaction creates."""
    return [outputs for _, _, outputs, _ in transactions(raw_block)]


def tx_totals(raw_block):
    """Output totals (satoshi) of each transaction in a legacy-format block."""
    return [sum(outputs) for outputs in tx_outputs(raw_block)]


def tx_fees(raw_block):
    """(fee, size) of each transaction but the coinbase, which pays none.

    Without witness data a virtual byte is a byte, so the size is both.
    """
    return [(sum(coin_spent_by(prev_txid)[0] for prev_txid, _ in inputs) - sum(outputs), size)
            for _, inputs, outputs, size in transactions(raw_block)[1:]]


def stored_rate(fee, size):
    """Satoshi per 1000 bytes, to the unit and then to three digits, halves up."""
    rate = int((Decimal(fee) * 1000 / size).quantize(Decimal(1), ROUND_HALF_UP))
    unit = Decimal(10) ** max(0, len(str(rate)) - 3)
    return int((rate / unit).quantize(Decimal(1), ROUND_HALF_UP) * unit)


# --- undo data (rev*.dat) ---------------------------------------------------


def coin_spent_by(prev_txid):
    """The coin an input spends: (amount, script, height, coinbase).

    No transaction in the synthetic chain created it, so it is made up from the
    txid the input names, and the same input always spends the same coin. It is
    worth more than any transaction here creates, so no fee is negative, and it
    names a height that even the shortest of these chains has.
    """
    seed = int.from_bytes(prev_txid[:8], "little")
    script = bytes([0x76, 0xA9, 0x14]) + hashlib.sha256(prev_txid).digest()[:20] + bytes([0x88, 0xAC])
    return 100_000_000_000 + (seed * 12_345 + 1) * 10 ** (seed % 4), script, seed % 50 + 1, seed % 2


def core_varint(n):
    """Bitcoin Core's VARINT, which is not the compact size of the block format."""
    out = [n & 0x7F]
    while n > 0x7F:
        n = (n >> 7) - 1
        out.append((n & 0x7F) | 0x80)
    return bytes(reversed(out))


def compress_amount(n):
    if n == 0:
        return 0
    e = 0
    while n % 10 == 0 and e < 9:
        n //= 10
        e += 1
    if e < 9:
        return 1 + (n // 10 * 9 + n % 10 - 1) * 10 + e
    return 1 + (n - 1) * 10 + 9


def undo_record(raw_block):
    """What the node writes to rev*.dat when it connects this block, framed."""
    spending = transactions(raw_block)[1:]                 # the first one is the coinbase
    payload = varint(len(spending))
    for _, inputs, _, _ in spending:
        payload += varint(len(inputs))
        for prev_txid, _ in inputs:
            amount, script, height, coinbase = coin_spent_by(prev_txid)
            payload += core_varint(height * 2 + coinbase) + core_varint(0)
            payload += core_varint(compress_amount(amount))
            payload += core_varint(0) + script[3:23]       # case 0: pay to public key hash
    return frame(payload) + dsha(raw_block[4:36] + payload)


def write_undo_files(blocks_dir, missing=0, key=DEFAULT_KEY):
    """Write rev*.dat beside every blk*.dat, for the blocks the node connected.

    Those are the main chain but the genesis block, in the order of the chain
    and beside the first copy of the block. `missing` leaves out that many of
    the first file's last records.
    """
    stored = {}
    paths = sorted(glob.glob(os.path.join(blocks_dir, "blk*.dat")))
    for path in paths:
        for raw in read_blk(path, key):
            stored.setdefault(display_hash(raw[:80]), (path, raw))
    records = {path: [] for path in paths}
    for name in expected_results(blocks_dir, confirmations=0, key=key)["main_chain"][1:]:
        path, raw = stored[name]
        records[path].append(undo_record(raw))
    if missing:
        del records[paths[0]][-missing:]
    for path, found in records.items():
        folder, name = os.path.split(path)
        with open(os.path.join(folder, name.replace("blk", "rev")), "wb") as f:
            f.write(xor(b"".join(found), key) + bytes(1024))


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
    sizes, amounts, spent, fees, coins = {}, {}, [], {}, {}
    for number, h in enumerate(chain):
        b = blocks[h]
        day = utc_day(struct.unpack("<I", b[68:72])[0])
        row = sizes.setdefault(day, [0] * 8)
        for total in tx_totals(b):
            row[max(k for k in range(8) if total >= LOW[k])] += 1
            amounts[day] = amounts.get(day, 0) + total
        fees.setdefault(day, []).extend(tx_fees(b))
        # Every output here can be spent, but for the one in the genesis block.
        made_and_used = coins.setdefault(day, [0, 0])
        if number > 0:
            made_and_used[0] += sum(map(len, tx_outputs(b)))
            made_and_used[1] += sum(len(inputs) for _, inputs, _, _ in transactions(b)[1:])
        for txid, inputs, _, _ in transactions(b)[1:]:
            for index, (prev_txid, position) in enumerate(inputs):
                amount, script, created, coinbase = coin_spent_by(prev_txid)
                spent.append([txid[::-1].hex(), index, prev_txid[::-1].hex(), position,
                              amount, script.hex(), created, coinbase])
    return {
        "main_chain": [h[::-1].hex() for h in chain],
        "sizes": sizes,
        "amounts_satoshi": amounts,
        "spent": sorted(spent),
        "coins": coins,
        "fees": {d: [sum(fee for fee, _ in paid),
                     statistics.median(stored_rate(*one) for one in paid) if paid else None]
                 for d, paid in fees.items()},
        "amounts": {d: a / 100_000_000 for d, a in amounts.items()},
    }


def save_expected(blocks_dir, out_path, confirmations=6):
    exp = expected_results(blocks_dir, confirmations)
    with open(out_path, "w") as f:
        json.dump(exp, f, indent=1)
    return exp
