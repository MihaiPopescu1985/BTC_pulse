"""Turn an output's script into the address it pays to.

An output is locked by a script, and most scripts follow one of a few fixed
shapes that hold a hash or a key. An address is that same hash or key spelled
for people, with a checksum, so the conversion reads the script and looks
nothing up.

**Not every script has an address, and then the answer is ``None``.** A script
that carries data, a bare public key and a bare multisig have none. Block
explorers often show a bare public key under the address of its hash; that is
the address of a different script, and is not done here. Bitcoin Core draws the
line in the same place.

**The conversion cannot be reversed for those**, so an address is something to
derive from a script and not a replacement for it.

Mainnet only.

    python -m datagen.addresses 76A914B8DA78F3B1A02948D050FA6FFDFE5C960F6AA52788AC
"""
from __future__ import annotations

import hashlib
import sys

P2PKH_VERSION = b"\x00"
P2SH_VERSION = b"\x05"
WITNESS_PREFIX = "bc"

BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
BECH32_ALPHABET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
BECH32_GENERATOR = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
# The constant separates the two checksums: witness version 0 is spelled in
# bech32 (BIP 173), every later version in bech32m (BIP 350).
BECH32_CONSTANT = 1
BECH32M_CONSTANT = 0x2BC830A3


def address_of(script: bytes) -> str | None:
    """The mainnet address a script pays to, or ``None`` when it has none."""
    size = len(script)
    # OP_DUP OP_HASH160 <20 bytes> OP_EQUALVERIFY OP_CHECKSIG
    if size == 25 and script[:3] == b"\x76\xa9\x14" and script[23:] == b"\x88\xac":
        return _base58check(P2PKH_VERSION + script[3:23])
    # OP_HASH160 <20 bytes> OP_EQUAL
    if size == 23 and script[:2] == b"\xa9\x14" and script[22:] == b"\x87":
        return _base58check(P2SH_VERSION + script[2:22])
    # A witness program: one version opcode, then one push of 2 to 40 bytes.
    if 4 <= size <= 42 and script[1] == size - 2:
        if script[0] == 0x00 and size - 2 in (20, 32):
            return _segwit(0, script[2:])
        if 0x51 <= script[0] <= 0x60:  # OP_1 to OP_16
            return _segwit(script[0] - 0x50, script[2:])
    return None


def _base58check(payload: bytes) -> str:
    checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    data = payload + checksum
    number = int.from_bytes(data, "big")
    digits = []
    while number:
        number, digit = divmod(number, 58)
        digits.append(BASE58_ALPHABET[digit])
    # A leading zero byte has no weight in the number, so it is written as a 1.
    leading_zeros = len(data) - len(data.lstrip(b"\x00"))
    return "1" * leading_zeros + "".join(reversed(digits))


def _segwit(version: int, program: bytes) -> str:
    values = [version, *_five_bit_groups(program)]
    constant = BECH32_CONSTANT if version == 0 else BECH32M_CONSTANT
    prefix = [ord(c) >> 5 for c in WITNESS_PREFIX] + [0] + [ord(c) & 31 for c in WITNESS_PREFIX]
    remainder = _polymod(prefix + values + [0] * 6) ^ constant
    checksum = [(remainder >> 5 * (5 - i)) & 31 for i in range(6)]
    return WITNESS_PREFIX + "1" + "".join(BECH32_ALPHABET[v] for v in values + checksum)


def _five_bit_groups(data: bytes) -> list[int]:
    bits = len(data) * 8
    padding = -bits % 5
    number = int.from_bytes(data, "big") << padding
    return [(number >> shift) & 31 for shift in range(bits + padding - 5, -1, -5)]


def _polymod(values: list[int]) -> int:
    checksum = 1
    for value in values:
        top = checksum >> 25
        checksum = (checksum & 0x1FFFFFF) << 5 ^ value
        for i, generator in enumerate(BECH32_GENERATOR):
            if (top >> i) & 1:
                checksum ^= generator
    return checksum


def main(arguments: list[str] | None = None) -> int:
    scripts = sys.argv[1:] if arguments is None else arguments
    if not scripts:
        print("usage: python -m datagen.addresses SCRIPT_HEX [SCRIPT_HEX ...]", file=sys.stderr)
        return 2
    for text in scripts:
        try:
            script = bytes.fromhex(text)
        except ValueError:
            print(f"not hexadecimal: {text}", file=sys.stderr)
            return 2
        print(address_of(script) or "no address")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
