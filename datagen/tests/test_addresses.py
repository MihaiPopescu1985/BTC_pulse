"""Tests for the conversion of an output script to an address.

The expected addresses are published ones -- the specifications' own vectors
and well known outputs -- so the encoder is not checked against itself.
"""
from __future__ import annotations

import pytest

from datagen import addresses
from datagen.addresses import address_of

KEY_HASH = "751e76e8199196d454941c45d1b3a323f1433bd6"
GENESIS_KEY = (
    "04678afdb0fe5548271967f1a67130b7105cd6a828e03909a67962e0ea1f61deb6"
    "49f6bc3f4cef38c4f35504e51ec112de5c384df7ba0b8d578a4c702b6bf11d5f"
)


@pytest.mark.parametrize(("script", "address"), [
    # The hash of the genesis key.
    pytest.param("76a91462e907b15cbf27d5425399ebf6f0fb50ebb88f1888ac",
                 "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa", id="p2pkh"),
    # An all-zero hash: every leading zero byte has to become a 1.
    pytest.param("76a914" + "00" * 20 + "88ac",
                 "1111111111111111111114oLvT2", id="p2pkh-leading-zeros"),
    # A well known 2-of-3 multisig script hash.
    pytest.param("a914f815b036d9bbbce5e9f2a00abd1bf3dc91e9551087",
                 "3QJmV3qfvL9SuYo34YihAf3sRCW3qSinyC", id="p2sh"),
    # BIP 173.
    pytest.param("0014" + KEY_HASH,
                 "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4", id="p2wpkh"),
    pytest.param("00201863143c14c5166804bd19203356da136c985678cd4d27a1b8c6329604903262",
                 "bc1qrp33g0q5c5txsp9arysrx4k6zdkfs4nce4xj0gdcccefvpysxf3qccfmv3", id="p2wsh"),
    # BIP 350: version 1 at 32 bytes, and versions nobody has given a use yet.
    pytest.param("512079be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798",
                 "bc1p0xlxvlhemja6c4dqv22uapctqupfhlxm9h8z3k2e72q4k9hcz7vqzk5jj0", id="p2tr"),
    pytest.param("5128" + KEY_HASH + KEY_HASH,
                 "bc1pw508d6qejxtdg4y5r3zarvary0c5xw7kw508d6qejxtdg4y5r3zarvary0c5xw7kt5nd6y",
                 id="witness-v1-40-bytes"),
    pytest.param("6002751e", "bc1sw50qgdz25j", id="witness-v16"),
])
def test_published_addresses(script, address):
    assert address_of(bytes.fromhex(script)) == address


@pytest.mark.parametrize("script", [
    pytest.param("", id="empty"),
    pytest.param("6a24aa21a9ed" + "00" * 32, id="data"),
    pytest.param("41" + GENESIS_KEY + "ac", id="bare-public-key"),
    pytest.param("51" + "21" + "02" * 33 + "51ae", id="bare-multisig"),
    pytest.param("0015" + "00" * 21, id="witness-v0-wrong-length"),
    pytest.param("5101" + "00", id="witness-program-too-short"),
    pytest.param("5129" + "00" * 41, id="witness-program-too-long"),
    pytest.param("5120" + "00" * 31, id="push-longer-than-the-script"),
    pytest.param("76a914" + "00" * 20 + "88ad", id="p2pkh-wrong-ending"),
    pytest.param("a914" + "00" * 20 + "88", id="p2sh-wrong-ending"),
])
def test_a_script_without_an_address(script):
    assert address_of(bytes.fromhex(script)) is None


def test_the_command_prints_one_line_per_script(capsys):
    assert addresses.main(["0014" + KEY_HASH, "6A00"]) == 0
    assert capsys.readouterr().out == "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4\nno address\n"


@pytest.mark.parametrize("arguments", [[], ["not hex"]])
def test_the_command_refuses_what_it_cannot_read(arguments, capsys):
    assert addresses.main(arguments) == 2
    assert capsys.readouterr().out == ""
