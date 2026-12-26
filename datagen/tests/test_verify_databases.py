"""Tests for the checks on the databases, against the rules and against a node.

Each test writes a small chain of its own, right in every way, and then breaks
one thing in it: a check that cannot fail proves nothing.
"""
from __future__ import annotations

import sqlite3
from decimal import Decimal

import pytest

from datagen import node_rpc, paths, verify_databases
from datagen.block_database import SCHEMA
from datagen.verify_databases import Coins

pytestmark = pytest.mark.usefixtures("temporary_database_dir")

BTC = 100_000_000
NAME = "blk00000.db"
SCRIPT, DATA = b"\x51", b"\x6a\x01"
LAST = 101


def raw(number: int) -> bytes:
    return number.to_bytes(32, "big")


def reward_of(height: int) -> int:
    return 1_000 + height


PAYMENT = 5_000


@pytest.fixture
def database(temporary_database_dir):
    """Blocks 0 to 101. The last one spends the reward of block 1: 50 BTC into 49, 1 in fees.

    It pays 30 BTC to a script and 19 to one that only carries data.
    """
    path = temporary_database_dir / NAME
    connection = sqlite3.connect(path)
    for table in SCHEMA:
        connection.execute(table)
    for height in range(LAST + 1):
        connection.execute("INSERT INTO block VALUES (?, ?, ?, ?, 486604799, 285, X'04', ?)",
                           (height + 1, raw(height + 1), raw(height), 1_000 + height, height > 0))
        connection.execute("INSERT INTO tx VALUES (?, ?, ?, 204, 816)",
                           (height + 1, height + 1, raw(reward_of(height))))
        connection.execute("INSERT INTO out VALUES (?, 0, ?, ?)",
                           (height + 1, 51 * BTC if height == LAST else 50 * BTC, SCRIPT))
    connection.execute("INSERT INTO tx VALUES (?, ?, ?, 300, 1200)", (PAYMENT, LAST + 1, raw(PAYMENT)))
    connection.execute("INSERT INTO out VALUES (?, 0, ?, ?)", (PAYMENT, 30 * BTC, SCRIPT))
    connection.execute("INSERT INTO out VALUES (?, 1, ?, NULL)", (PAYMENT, 19 * BTC))
    connection.execute("INSERT INTO spent VALUES (?, 0, ?, 0, ?, ?, 1, 1)",
                       (PAYMENT, raw(reward_of(1)), 50 * BTC, SCRIPT))
    connection.commit()
    connection.close()

    chain = sqlite3.connect(paths.chain_db())
    chain.execute("CREATE TABLE main_chain (height INTEGER, hash BLOB, db_file TEXT)")
    chain.executemany("INSERT INTO main_chain VALUES (?, ?, ?)",
                      [(height, raw(height + 1), NAME) for height in range(LAST + 1)])
    chain.commit()
    chain.close()
    return path


def change(database, statement: str) -> None:
    connection = sqlite3.connect(database)
    connection.execute(statement)
    connection.commit()
    connection.close()


# --- the rules --------------------------------------------------------------


def test_a_chain_that_keeps_the_rules_has_no_problems(database):
    checked = verify_databases.check(database)

    assert checked.problems == []
    assert checked.blocks == LAST + 1
    # 101 rewards after the genesis block, and the payment that is not data.
    assert checked.spendable == Coins(102, 100 * 50 * BTC + 51 * BTC + 30 * BTC)
    assert checked.spent == Coins(1, 50 * BTC)
    assert checked.seen_twice == 1


@pytest.mark.parametrize("statement, problem", [
    pytest.param(f"UPDATE out SET amount = amount + {2 * BTC} WHERE tx_id = {PAYMENT} AND position = 0",
                 "spends 5000000000 and creates 5100000000", id="a-payment-creates-money"),
    pytest.param(f"UPDATE out SET amount = amount + 1 WHERE tx_id = {LAST + 1}",
                 "block 101 takes 5100000001", id="a-reward-is-too-large"),
    pytest.param("UPDATE out SET amount = amount + 1 WHERE tx_id = 6",
                 "block 5 takes 5000000001", id="a-reward-without-fees-is-too-large"),
    pytest.param("DELETE FROM spent", "block 101 has 2 transactions that spend nothing",
                 id="a-spent-coin-is-missing"),
    pytest.param("DELETE FROM out WHERE tx_id = 6", "in block 5 spends None and creates None",
                 id="outputs-are-missing"),
    pytest.param("DELETE FROM tx WHERE id = 6", "block 5 has 0 transactions", id="a-reward-is-missing"),
    pytest.param("UPDATE block SET undo = 0 WHERE id = 6", "block 5 has no undo data", id="no-undo-data"),
    pytest.param("UPDATE spent SET height = 2", "1 coins are spent before", id="a-reward-spent-too-early"),
    pytest.param("UPDATE spent SET height = 102, coinbase = 0", "1 coins are spent before",
                 id="a-coin-from-the-future"),
    pytest.param("UPDATE spent SET amount = amount + 1", "1 of 1 coins differ", id="another-amount"),
    pytest.param("UPDATE spent SET script = X'52'", "1 of 1 coins differ", id="another-script"),
])
def test_a_broken_rule_is_reported(database, statement, problem):
    change(database, statement)

    assert problem in "\n".join(verify_databases.check(database).problems)


def test_a_repeated_reward_may_be_missing_where_the_chain_repeated_it(database):
    change(database, "DELETE FROM out WHERE tx_id = 6")
    change(database, "DELETE FROM tx WHERE id = 6")
    connection = sqlite3.connect(paths.chain_db())
    connection.execute("UPDATE main_chain SET height = 91842 WHERE height = 5")
    connection.commit()
    connection.close()

    assert verify_databases.check(database).problems == []


def test_blocks_off_the_main_chain_are_not_judged(database):
    change(database, "UPDATE out SET amount = amount * 9 WHERE tx_id = 6")
    connection = sqlite3.connect(paths.chain_db())
    connection.execute("DELETE FROM main_chain WHERE height = 5")
    connection.commit()
    connection.close()

    checked = verify_databases.check(database)

    assert (checked.problems, checked.blocks) == ([], LAST)


def test_the_subsidy_halves():
    assert [verify_databases.subsidy(height) for height in (0, 209_999, 210_000, 840_000)] == [
        50 * BTC, 50 * BTC, 25 * BTC, 312_500_000,
    ]


def test_several_databases_are_all_checked(database):
    second = database.with_name("blk00001.db")
    second.write_bytes(database.read_bytes())

    found = dict(verify_databases.check_all([database, second], at_once=2))

    assert {path.name: checked.blocks for path, checked in found.items()} == {NAME: 102, "blk00001.db": 0}


# --- against the node -------------------------------------------------------


def node_view(height: int) -> dict:
    """Block ``height`` as a node tells it. Later than the last stored one, it pays 50 BTC."""
    def output(position, btc, script):
        return {"n": position, "value": Decimal(btc), "scriptPubKey": {"hex": script.hex()}}

    transactions = [{
        "txid": raw(reward_of(height)).hex(), "size": 204, "weight": 816,
        "vin": [{"coinbase": "04"}],
        "vout": [output(0, 51 if height == LAST else 50, SCRIPT)],
    }]
    if height == LAST:
        transactions.append({
            "txid": raw(PAYMENT).hex(), "size": 300, "weight": 1200,
            "vin": [{"txid": raw(reward_of(1)).hex(), "vout": 0, "prevout": {
                "generated": True, "height": 1, "value": Decimal(50), "scriptPubKey": {"hex": SCRIPT.hex()}}}],
            "vout": [output(0, 30, SCRIPT), output(1, 19, DATA)],
        })
    block = {"time": 1_000 + height, "bits": "1d00ffff", "size": 285, "tx": transactions}
    if height:
        block["previousblockhash"] = raw(height).hex()
    return block


@pytest.fixture
def node(fake_node):
    """A node two blocks further than the databases."""
    def plain(value):
        if isinstance(value, Decimal):
            return float(value)
        if isinstance(value, dict):
            return {key: plain(item) for key, item in value.items()}
        return [plain(item) for item in value] if isinstance(value, list) else value

    fake_node.view = node_view
    fake_node.answers = {
        "getblock": lambda given: plain(fake_node.view(int(given[0], 16) - 1)),
        "getblockhash": lambda given: raw(given[0] + 1).hex(),
        "gettxoutsetinfo": lambda given: {
            "height": LAST + 2, "txouts": 103, "total_amount": 50 * 100 + 51 + 30 - 50 + 2 * 50},
    }
    with node_rpc.Node(fake_node.url, cookie=fake_node.cookie) as connection:
        connection.fake = fake_node
        yield connection


@pytest.mark.parametrize("height", [0, 5, LAST])
def test_a_block_is_the_same_here_and_at_the_node(database, node, height):
    block_hash = raw(height + 1).hex()

    assert verify_databases.difference(
        verify_databases.stored_block(database, block_hash), verify_databases.node_block(node, block_hash)
    ) is None


@pytest.mark.parametrize("statement, difference", [
    (f"UPDATE block SET bits = 1 WHERE id = {LAST + 1}", "header"),
    (f"UPDATE tx SET weight = 1 WHERE id = {PAYMENT}", "transaction of"),
    (f"UPDATE out SET script = X'6a' WHERE tx_id = {PAYMENT}", "outputs of"),
    ("UPDATE spent SET prev_position = 1", "spent coins of"),
    (f"DELETE FROM tx WHERE id = {PAYMENT}", "1 transactions here, 2 at the node"),
])
def test_a_block_that_differs_from_the_node_says_where(database, node, statement, difference):
    change(database, statement)
    block_hash = raw(LAST + 1).hex()

    assert difference in verify_databases.difference(
        verify_databases.stored_block(database, block_hash), verify_databases.node_block(node, block_hash)
    )


def test_the_unspent_coins_are_the_ones_the_node_had_at_that_block(database, node):
    checked = verify_databases.check(database)

    here = Coins(checked.spendable.count - checked.spent.count,
                 checked.spendable.satoshi - checked.spent.satoshi)

    assert verify_databases.unspent_at(node, LAST) == here


def test_the_sample_is_spread_over_the_whole_chain():
    assert verify_databases.evenly(range(101), 3) == [0, 50, 100]
    assert verify_databases.evenly(range(3), 9) == [0, 1, 2]
    assert verify_databases.evenly(range(9), 1) == [0]


# --- the command ------------------------------------------------------------


@pytest.fixture
def command(database, node, monkeypatch):
    monkeypatch.setenv(node_rpc.URL_VARIABLE, node.fake.url)
    return lambda: verify_databases.main(["--sample", "3", "--datadir", str(node.fake.cookie.parent)])


def test_the_command_succeeds_when_everything_agrees(command, capsys):
    assert command() == 0
    assert "everything agrees" in capsys.readouterr().out


def test_the_command_fails_on_a_broken_rule(command, database, capsys):
    change(database, "UPDATE block SET undo = 0 WHERE id = 6")

    assert command() == 1
    assert "WRONG: block 5 has no undo data" in capsys.readouterr().out


def test_the_command_fails_when_the_node_has_other_coins(command, node, capsys):
    node.fake.answers["gettxoutsetinfo"] = lambda given: {
        "height": LAST, "txouts": 101, "total_amount": 5_030}

    assert command() == 1
    assert "1 things are wrong" in capsys.readouterr().out
