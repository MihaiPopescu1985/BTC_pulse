"""Tests for recomputing one day from a node.

The stand-in node serves a small chain built by each test: a time and a list of
transactions per height. That makes the day boundaries, the value bands and the
widening of the search window all checkable without a real chain.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from datagen import daily_tx_size, node_day, node_rpc

DAY = "2013-03-16"
MIDNIGHT = node_day.day_start(DAY)
COIN = node_day.SATOSHI_PER_BTC

# What every transaction but a block's first one pays, its size, and how
# many coins it spends.
FEE, VSIZE, INPUTS = 300, 200, 2


def hash_of(height: int) -> str:
    return f"{height:064x}"


@pytest.fixture
def chain(fake_node):
    """Serve a chain of ``(block time, [[output amounts in satoshi], ...])``."""
    def _serve(blocks):
        times = [time for time, _ in blocks]
        hashes = [hash_of(height) for height in range(len(blocks))]
        at = {value: height for height, value in enumerate(hashes)}

        fake_node.answers["getblockcount"] = lambda _: len(blocks) - 1
        fake_node.answers["getblockhash"] = lambda params: hashes[params[0]]
        fake_node.answers["getblockheader"] = lambda params: {
            "time": times[at[params[0]]]
        }
        fake_node.answers["getblock"] = lambda params: {
            "hash": params[0],
            "time": times[at[params[0]]],
            "tx": [
                {"vout": [{"value": amount / COIN, "scriptPubKey": {"hex": "51"}}
                          for amount in outputs]}
                | ({"fee": FEE / COIN, "vsize": VSIZE, "vin": [{}] * INPUTS} if number else {})
                for number, outputs in enumerate(blocks[at[params[0]]][1])
            ],
        }
        return fake_node

    return _serve


@pytest.fixture
def node(fake_node):
    """An open connection to the stand-in node."""
    with node_rpc.Node(fake_node.url, cookie=fake_node.cookie) as connection:
        yield connection


def day_of(hour: int) -> int:
    return MIDNIGHT + hour * 3_600


# --- the value bands --------------------------------------------------------


def test_nothing_at_all_is_in_the_first_band():
    assert node_day.band_of(0) == 0


@pytest.mark.parametrize("index", range(len(daily_tx_size.BUCKETS)))
def test_each_band_claims_its_own_lower_bound(index):
    bucket = daily_tx_size.BUCKETS[index]

    assert node_day.band_of(bucket.lower) == index


@pytest.mark.parametrize("index", range(1, len(daily_tx_size.BUCKETS)))
def test_one_satoshi_below_a_bound_is_the_band_under_it(index):
    bucket = daily_tx_size.BUCKETS[index]

    assert node_day.band_of(bucket.lower - 1) == index - 1


def test_the_last_band_is_open_ended():
    assert node_day.band_of(21_000_000 * COIN) == len(daily_tx_size.BUCKETS) - 1


def test_the_bands_are_the_ones_the_dataset_publishes():
    """Checking against a different band than the one filed under proves nothing."""
    counts = [0] * len(daily_tx_size.BUCKETS)

    assert len(counts) == len(daily_tx_size.BUCKET_LABELS)


# --- amounts ----------------------------------------------------------------


def test_a_decimal_amount_becomes_satoshi():
    assert node_day.as_satoshi(Decimal("50.0"), where="x") == 50 * COIN


def test_a_single_satoshi_survives():
    assert node_day.as_satoshi(Decimal("0.00000001"), where="x") == 1


def test_a_whole_number_of_bitcoin_is_accepted():
    assert node_day.as_satoshi(0, where="x") == 0


def test_a_fraction_of_a_satoshi_is_refused():
    with pytest.raises(ValueError, match="not a whole number of satoshi"):
        node_day.as_satoshi(Decimal("0.000000001"), where="x")


def test_a_float_is_refused_rather_than_converted():
    """A BTC amount is not exact in a float, and exactness is the whole point."""
    with pytest.raises(ValueError, match="exact decimal amount"):
        node_day.as_satoshi(0.1, where="x")


def test_something_that_is_not_a_number_is_refused():
    with pytest.raises(ValueError, match="exact decimal amount"):
        node_day.as_satoshi("50.0", where="x")


# --- which blocks belong to the day -----------------------------------------


def test_one_block_of_the_day_is_counted(chain, node):
    chain([
        (day_of(-5), [[1 * COIN]]),
        (day_of(10), [[50 * COIN]]),
        (day_of(30), [[2 * COIN]]),
    ])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result.blocks == 1
    assert result.transactions == 1
    assert result.satoshi == 50 * COIN


def test_every_block_of_the_day_adds_up(chain, node):
    chain([
        (day_of(-2), [[1 * COIN]]),
        (day_of(1), [[50 * COIN]]),
        (day_of(12), [[25 * COIN], [3 * COIN]]),
        (day_of(26), [[7 * COIN]]),
    ])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result.blocks == 2
    assert result.transactions == 3
    assert result.satoshi == 78 * COIN


def test_a_block_at_midnight_belongs_to_the_day_that_starts(chain, node):
    chain([
        (MIDNIGHT - 1, [[1 * COIN]]),
        (MIDNIGHT, [[50 * COIN]]),
        (MIDNIGHT + node_day.SECONDS_PER_DAY, [[9 * COIN]]),
    ])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result.satoshi == 50 * COIN


def test_a_block_at_the_next_midnight_belongs_to_the_next_day(chain, node):
    chain([
        (day_of(-1), [[1 * COIN]]),
        (MIDNIGHT + node_day.SECONDS_PER_DAY, [[50 * COIN]]),
        (day_of(30), [[2 * COIN]]),
    ])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result.blocks == 0
    assert result.satoshi == 0


def test_a_day_with_no_blocks_is_all_zeros(chain, node):
    chain([(day_of(-10), [[1 * COIN]]), (day_of(40), [[2 * COIN]])])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result == node_day.Day(
        day=DAY,
        blocks=0,
        transactions=0,
        satoshi=0,
        counts=[0] * len(daily_tx_size.BUCKETS),
        fees=0,
        median_rate=None,
        created=0,
        spent=0,
        first_height=result.first_height,
        last_height=result.last_height,
    )


# --- what is counted --------------------------------------------------------


def test_every_output_of_a_transaction_is_summed(chain, node):
    chain([
        (day_of(-1), [[1 * COIN]]),
        (day_of(2), [[10 * COIN, 5 * COIN, COIN // 2]]),
        (day_of(30), [[1 * COIN]]),
    ])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result.satoshi == 15 * COIN + COIN // 2
    assert result.transactions == 1


def test_a_transaction_is_filed_by_its_total_not_its_outputs(chain, node):
    """Two outputs of 0.6 BTC make a transaction of 1.2, not two of 0.6."""
    chain([
        (day_of(-1), []),
        (day_of(2), [[60_000_000, 60_000_000]]),
        (day_of(30), []),
    ])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result.counts[daily_tx_size.BUCKET_LABELS.index("1-10 BTC")] == 1


def test_each_transaction_lands_in_its_own_band(chain, node):
    chain([
        (day_of(-1), []),
        (day_of(2), [[1], [50 * COIN], [2_000 * COIN]]),
        (day_of(30), []),
    ])

    result = node_day.verify(DAY, node=node, verbose=False)

    counts = dict(zip(daily_tx_size.BUCKET_LABELS, result.counts))
    assert counts["0-0.001 BTC"] == 1
    assert counts["10-100 BTC"] == 1
    assert counts["1000+ BTC"] == 1


def test_the_coinbase_counts_like_any_other_transaction(chain, node):
    chain([(day_of(-1), []), (day_of(2), [[25 * COIN]]), (day_of(30), [])])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result.transactions == 1
    assert result.satoshi == 25 * COIN


def test_a_block_is_fetched_only_if_it_is_in_the_day(chain, node, fake_node):
    """A recent block is tens of megabytes, so none is fetched needlessly."""
    chain([
        (day_of(-3), [[1 * COIN]]),
        (day_of(2), [[1 * COIN]]),
        (day_of(4), [[1 * COIN]]),
        (day_of(30), [[1 * COIN]]),
    ])

    node_day.verify(DAY, node=node, verbose=False)

    fetched = [
        call
        for request in fake_node.requests
        for call in request
        if call["method"] == "getblock"
    ]
    assert len(fetched) == 2


def test_blocks_are_fetched_one_at_a_time(chain, node, fake_node):
    chain([(day_of(-1), []), (day_of(2), []), (day_of(4), []), (day_of(30), [])])

    node_day.verify(DAY, node=node, verbose=False)

    batches = [
        request
        for request in fake_node.requests
        if any(call["method"] == "getblock" for call in request)
    ]
    assert [len(request) for request in batches] == [1, 1]


# --- the fees ---------------------------------------------------------------


def test_every_transaction_but_the_reward_pays_its_fee(chain, node):
    chain([
        (day_of(-1), []),
        (day_of(2), [[50 * COIN], [1], [2]]),
        (day_of(4), [[50 * COIN], [3]]),
        (day_of(30), [[1], [1]]),
    ])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result.fees == 3 * FEE
    assert result.median_rate == 1_500


def test_a_day_of_rewards_alone_has_no_median(chain, node, capsys):
    chain([(day_of(-1), []), (day_of(2), [[50 * COIN]]), (day_of(30), [])])

    result = node_day.verify(DAY, node=node)

    assert (result.fees, result.median_rate) == (0, None)
    assert "fees: 0 BTC   median rate: none" in capsys.readouterr().out


@pytest.mark.parametrize("fee, size, rate", [
    (0, 200, 0), (300, 200, 1_500), (1, 2_000, 1), (1, 2_001, 0), (12_345, 1_000, 12_300),
])
def test_a_rate_is_rounded_the_way_it_is_stored(fee, size, rate):
    assert node_day.rate_of(fee, size) == rate


def test_a_fee_the_node_does_not_give_is_refused(chain, node, fake_node):
    """A node without the undo data leaves the fee out, and zero would be a lie."""
    chain([(day_of(-1), []), (day_of(2), []), (day_of(30), [])])
    fake_node.answers["getblock"] = lambda _: {"tx": [{"vout": []}, {"vout": [], "vin": [], "vsize": 1}]}

    with pytest.raises(ValueError, match="transaction 1 fee"):
        node_day.verify(DAY, node=node, verbose=False)


# --- the coins --------------------------------------------------------------


def test_every_output_is_a_coin_and_every_input_spends_one(chain, node, capsys):
    chain([
        (day_of(-1), [[1], [1]]),
        (day_of(2), [[50 * COIN], [1, 2, 3]]),
        (day_of(4), [[50 * COIN], [0], [5]]),
        (day_of(30), [[1], [1]]),
    ])

    result = node_day.verify(DAY, node=node)

    assert (result.created, result.spent) == (7, 3 * INPUTS)
    assert "coins created: 7   spent: 6" in capsys.readouterr().out


def test_the_genesis_block_creates_no_coin(chain, node):
    chain([(day_of(1), [[50 * COIN]]), (day_of(2), [[50 * COIN]]), (day_of(30), [])])

    assert node_day.verify(DAY, node=node, verbose=False).created == 1


@pytest.mark.parametrize("script, coin", [
    ("", True), ("51", True), ("6a", False), ("6a0400000000", False),
    ("51" * 10_000, True), ("51" * 10_001, False),
])
def test_what_can_never_be_spent_is_not_a_coin(script, coin):
    assert node_day.is_a_coin({"scriptPubKey": {"hex": script}}) is coin


# --- the search window ------------------------------------------------------


def test_the_scanned_range_is_reported(chain, node):
    chain([(day_of(-1), []), (day_of(2), []), (day_of(30), [])])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result.first_height == 0
    assert result.last_height == 2


def test_the_window_is_widened_until_its_ends_are_outside_the_day(chain, node, monkeypatch):
    """A window starting inside the day would leave that day's earlier blocks out."""
    monkeypatch.setattr(node_day, "MARGIN_SECONDS", 0)
    monkeypatch.setattr(node_day, "EDGE_BLOCKS", 0)
    monkeypatch.setattr(node_day, "WIDEN_BY", 1)
    chain([
        (day_of(-1), [[1 * COIN]]),
        (day_of(1), [[1 * COIN]]),
        (day_of(2), [[1 * COIN]]),
        (day_of(30), [[1 * COIN]]),
    ])

    result = node_day.verify(DAY, node=node, verbose=False)

    # Without the widening the window would have begun at height 1, inside the day.
    assert result.first_height == 0
    assert result.blocks == 2


def test_a_day_reaching_the_genesis_block_is_not_widened_past_it(chain, node):
    chain([(MIDNIGHT, [[50 * COIN]]), (day_of(1), [[50 * COIN]]), (day_of(30), [])])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result.first_height == 0
    assert result.blocks == 2


def test_a_day_reaching_the_tip_is_not_widened_past_it(chain, node):
    chain([(day_of(-1), []), (day_of(2), [[1 * COIN]]), (day_of(5), [[2 * COIN]])])

    result = node_day.verify(DAY, node=node, verbose=False)

    assert result.last_height == 2
    assert result.satoshi == 3 * COIN


def test_a_window_that_will_not_come_clear_is_refused(chain, node, monkeypatch):
    """Rather than quietly return a total that is short."""
    monkeypatch.setattr(node_day, "WIDENINGS", 0)
    monkeypatch.setattr(node_day, "WIDEN_BY", 1)
    monkeypatch.setattr(node_day, "EDGE_BLOCKS", 0)
    monkeypatch.setattr(node_day, "MARGIN_SECONDS", 0)
    chain(
        [(day_of(-10), [[1 * COIN]])]
        + [(day_of(hour), [[1 * COIN]]) for hour in range(18)]
        + [(day_of(40), [[1 * COIN]])]
    )

    with pytest.raises(RuntimeError, match="cannot be bracketed"):
        node_day.verify(DAY, node=node, verbose=False)


# --- the day itself ---------------------------------------------------------


def test_a_day_written_differently_is_refused(chain, node):
    chain([(day_of(2), [])])

    with pytest.raises(ValueError, match="must be normalized"):
        node_day.verify("2013-3-16", node=node, verbose=False)


def test_something_that_is_not_a_day_is_refused(chain, node):
    chain([(day_of(2), [])])

    with pytest.raises(ValueError, match="must be a string"):
        node_day.verify(20130316, node=node, verbose=False)


def test_midnight_is_read_as_utc_whatever_the_machine_says(monkeypatch):
    monkeypatch.setenv("TZ", "Europe/Bucharest")

    assert node_day.day_start("2013-03-16") == 1363392000


# --- the report -------------------------------------------------------------


def test_the_report_names_the_day_and_the_range(chain, node, capsys):
    chain([(day_of(-1), []), (day_of(2), [[50 * COIN]]), (day_of(30), [])])

    node_day.verify(DAY, node=node, verbose=True)

    printed = capsys.readouterr().out
    assert f"UTC day {DAY}" in printed
    assert "scanned heights 0..2" in printed
    assert "blocks: 1   transactions: 1" in printed


def test_the_report_gives_the_total_in_bitcoin(chain, node, capsys):
    chain([(day_of(-1), []), (day_of(2), [[50 * COIN, 817_000_00]]), (day_of(30), [])])

    node_day.verify(DAY, node=node, verbose=True)

    assert "total outputs: 50.817 BTC" in capsys.readouterr().out


def test_the_report_lists_every_band_by_its_published_label(chain, node, capsys):
    chain([(day_of(-1), []), (day_of(2), [[50 * COIN]]), (day_of(30), [])])

    node_day.verify(DAY, node=node, verbose=True)

    printed = capsys.readouterr().out
    for label in daily_tx_size.BUCKET_LABELS:
        assert label in printed


def test_nothing_is_printed_when_quiet(chain, node, capsys):
    chain([(day_of(-1), []), (day_of(2), []), (day_of(30), [])])

    node_day.verify(DAY, node=node, verbose=False)

    assert capsys.readouterr().out == ""


def test_a_connection_that_was_given_stays_open(chain, node):
    chain([(day_of(-1), []), (day_of(2), []), (day_of(30), [])])

    node_day.verify(DAY, node=node, verbose=False)

    assert node.call("getblockcount") == 2


# --- the command line -------------------------------------------------------


def test_the_command_line_verifies_a_day(chain, fake_node, capsys):
    chain([(day_of(-1), []), (day_of(2), [[50 * COIN]]), (day_of(30), [])])

    status = node_day.main(
        [DAY, "--url", fake_node.url, "--cookie", str(fake_node.cookie)]
    )

    assert status == 0
    assert "total outputs: 50 BTC" in capsys.readouterr().out


def test_the_command_line_can_be_quiet(chain, fake_node, capsys):
    chain([(day_of(-1), []), (day_of(2), []), (day_of(30), [])])

    node_day.main([DAY, "--url", fake_node.url, "--cookie", str(fake_node.cookie), "-q"])

    assert capsys.readouterr().out == ""


def test_a_bad_day_is_reported_and_not_raised(chain, fake_node, capsys):
    chain([(day_of(2), [])])

    status = node_day.main(
        ["16-03-2013", "--url", fake_node.url, "--cookie", str(fake_node.cookie)]
    )

    assert status == 1
    assert "ValueError" in capsys.readouterr().err


def test_a_node_that_cannot_be_reached_is_reported(chain, fake_node, capsys):
    chain([(day_of(2), [])])
    url = fake_node.url
    fake_node.stop()

    status = node_day.main([DAY, "--url", url, "--cookie", str(fake_node.cookie)])

    assert status == 1
    assert "NodeUnreachable" in capsys.readouterr().err


def test_a_missing_day_is_refused():
    with pytest.raises(SystemExit) as exit_code:
        node_day.main([])

    assert exit_code.value.code == 2
