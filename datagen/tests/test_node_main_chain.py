"""Tests for fetching the node's main-chain hashes.

The stand-in node answers with a hash made from the height, so a list of them
can be checked position by position: whatever is at index 7 must be the hash the
node gave for height 7, or the file's one promise is broken.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from conftest import NodeFault
from datagen import node_main_chain, node_rpc, paths

TOP = 11


def hash_of(height: int) -> str:
    """A plausible block hash that says which height it belongs to."""
    return f"{height:064x}"


@pytest.fixture
def chain_node(fake_node):
    """A stand-in node holding heights 0..TOP."""
    fake_node.answers["getblockcount"] = lambda _: TOP
    fake_node.answers["getblockhash"] = lambda params: hash_of(params[0])
    return fake_node


@pytest.fixture
def node(chain_node):
    """An open connection to the stand-in node."""
    with node_rpc.Node(chain_node.url, cookie=chain_node.cookie) as connection:
        yield connection


# --- fetching ---------------------------------------------------------------


def test_every_height_comes_back_in_order(node):
    hashes = node_main_chain.fetch(node, TOP, verbose=False)

    assert hashes == [hash_of(height) for height in range(TOP + 1)]


def test_heights_are_asked_for_in_batches(chain_node, node):
    node_main_chain.fetch(node, TOP, batch=5, verbose=False)

    assert [len(request) for request in chain_node.requests] == [5, 5, 2]


def test_a_chain_that_divides_evenly_sends_no_empty_batch(chain_node, node):
    node_main_chain.fetch(node, 5, batch=3, verbose=False)

    assert [len(request) for request in chain_node.requests] == [3, 3]


def test_a_batch_larger_than_the_chain_is_one_request(chain_node, node):
    node_main_chain.fetch(node, TOP, batch=10_000, verbose=False)

    assert len(chain_node.requests) == 1


def test_the_genesis_block_alone_is_a_valid_fetch(node):
    assert node_main_chain.fetch(node, 0, verbose=False) == [hash_of(0)]


def test_a_hash_of_the_wrong_length_names_the_height(chain_node, node):
    chain_node.answers["getblockhash"] = (
        lambda params: "abc" if params[0] == 4 else hash_of(params[0])
    )

    with pytest.raises(ValueError, match="hash of block 4"):
        node_main_chain.fetch(node, TOP, verbose=False)


def test_an_answer_that_is_not_text_is_refused(chain_node, node):
    chain_node.answers["getblockhash"] = lambda params: params[0]

    with pytest.raises(ValueError, match="must be a block hash"):
        node_main_chain.fetch(node, TOP, verbose=False)


def test_a_hash_with_characters_that_are_not_hexadecimal_is_refused(chain_node, node):
    chain_node.answers["getblockhash"] = lambda _: "z" * 64

    with pytest.raises(ValueError, match="hexadecimal"):
        node_main_chain.fetch(node, 0, verbose=False)


def test_upper_case_is_brought_down(chain_node, node):
    chain_node.answers["getblockhash"] = lambda params: hash_of(params[0]).upper()

    assert node_main_chain.fetch(node, 0, verbose=False) == [hash_of(0)]


def test_a_negative_height_is_refused(node):
    with pytest.raises(ValueError, match="genesis block"):
        node_main_chain.fetch(node, -1, verbose=False)


def test_a_height_that_is_not_a_number_is_refused(node):
    with pytest.raises(ValueError, match="whole number of blocks"):
        node_main_chain.fetch(node, "100", verbose=False)


def test_a_batch_of_nothing_is_refused(node):
    """It would ask for no heights, make no progress, and never finish."""
    with pytest.raises(ValueError, match="at least one height"):
        node_main_chain.fetch(node, TOP, batch=0, verbose=False)


def test_a_batch_that_is_not_a_number_is_refused(node):
    with pytest.raises(ValueError, match="whole number of heights"):
        node_main_chain.fetch(node, TOP, batch=1.5, verbose=False)


def test_progress_is_reported_as_the_fetch_goes(chain_node, node, capsys, monkeypatch):
    monkeypatch.setattr(node_main_chain, "PROGRESS_EVERY", 4)

    node_main_chain.fetch(node, TOP, batch=4, verbose=False)
    assert capsys.readouterr().out == ""

    node_main_chain.fetch(node, TOP, batch=4, verbose=True)
    printed = capsys.readouterr().out
    assert "4/12 hashes" in printed
    assert "12/12 hashes" in printed


# --- writing the file -------------------------------------------------------


def test_the_line_number_is_the_height(node, tmp_path):
    target = tmp_path / "hashes.txt"

    node_main_chain.dump(path=target, node=node, verbose=False)

    lines = target.read_text().splitlines()
    assert lines == [hash_of(height) for height in range(TOP + 1)]


def test_the_file_ends_with_a_newline(node, tmp_path):
    target = tmp_path / "hashes.txt"

    node_main_chain.dump(path=target, node=node, verbose=False)

    assert target.read_text().endswith(f"{hash_of(TOP)}\n")


def test_what_was_written_is_reported(node, tmp_path):
    target = tmp_path / "hashes.txt"

    result = node_main_chain.dump(path=target, node=node, verbose=False)

    assert result.path == target
    assert result.hashes == TOP + 1
    assert result.top_height == TOP
    assert result.seconds >= 0
    assert result.rate >= 0


def test_the_top_height_comes_from_the_node_by_default(chain_node, node, tmp_path):
    node_main_chain.dump(path=tmp_path / "hashes.txt", node=node, verbose=False)

    asked = [call["method"] for request in chain_node.requests for call in request]
    assert "getblockcount" in asked


def test_a_given_top_height_is_not_second_guessed(chain_node, node, tmp_path):
    result = node_main_chain.dump(
        top_height=3, path=tmp_path / "hashes.txt", node=node, verbose=False
    )

    asked = [call["method"] for request in chain_node.requests for call in request]
    assert "getblockcount" not in asked
    assert result.hashes == 4


def test_a_shorter_chain_leaves_nothing_of_the_longer_one(node, tmp_path):
    """A chain that shrank must not leave the old tail below the new tip."""
    target = tmp_path / "hashes.txt"
    node_main_chain.dump(path=target, node=node, verbose=False)

    node_main_chain.dump(top_height=2, path=target, node=node, verbose=False)

    assert target.read_text().splitlines() == [hash_of(h) for h in range(3)]


def test_a_failed_fetch_leaves_the_previous_file_untouched(chain_node, node, tmp_path):
    target = tmp_path / "hashes.txt"
    node_main_chain.dump(path=target, node=node, verbose=False)
    before = target.read_text()

    def refuse(params):
        if params[0] > 5:
            raise NodeFault("Block height out of range")
        return hash_of(params[0])

    chain_node.answers["getblockhash"] = refuse
    with pytest.raises(node_rpc.RpcError):
        node_main_chain.dump(path=target, node=node, verbose=False)

    assert target.read_text() == before


def test_the_configured_location_is_used_when_none_is_given(
    node, temporary_database_dir
):
    result = node_main_chain.dump(node=node, verbose=False)

    assert result.path == paths.main_chain_hashes()
    assert result.path.parent == temporary_database_dir


def test_a_missing_database_directory_names_the_variable(node, monkeypatch, tmp_path):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path / "not-mounted"))

    with pytest.raises(FileNotFoundError, match=paths.DATABASE_DIR_VARIABLE):
        node_main_chain.dump(node=node, verbose=False)


def test_a_connection_that_was_given_stays_open(node, tmp_path):
    node_main_chain.dump(path=tmp_path / "hashes.txt", node=node, verbose=False)

    assert node.call("getblockcount") == TOP


def test_a_connection_opened_here_is_closed_again(chain_node, monkeypatch, tmp_path):
    monkeypatch.setenv(node_rpc.URL_VARIABLE, chain_node.url)
    monkeypatch.setenv(node_rpc.DATADIR_VARIABLE, str(chain_node.cookie.parent))
    opened: list[node_rpc.Node] = []
    real = node_rpc.Node

    def remember(*args, **options):
        connection = real(*args, **options)
        opened.append(connection)
        return connection

    monkeypatch.setattr(node_rpc, "Node", remember)
    node_main_chain.dump(path=tmp_path / "hashes.txt", verbose=False)

    assert len(opened) == 1
    assert opened[0]._connection is None


def test_the_run_says_which_node_it_asked(node, tmp_path, capsys):
    node_main_chain.dump(path=tmp_path / "hashes.txt", node=node, verbose=True)

    printed = capsys.readouterr().out
    assert node.url in printed
    assert node.cookie_source in printed
    assert f"{TOP + 1} hashes" in printed


def test_nothing_is_printed_when_quiet(node, tmp_path, capsys):
    node_main_chain.dump(path=tmp_path / "hashes.txt", node=node, verbose=False)

    assert capsys.readouterr().out == ""


# --- reading the file back --------------------------------------------------


def test_a_dump_reads_back_as_it_was_written(node, tmp_path):
    target = tmp_path / "hashes.txt"
    node_main_chain.dump(path=target, node=node, verbose=False)

    assert node_main_chain.load(target) == [hash_of(h) for h in range(TOP + 1)]


def test_the_position_in_the_list_is_the_height(tmp_path):
    target = tmp_path / "hashes.txt"
    target.write_text("".join(f"{hash_of(h)}\n" for h in range(4)))

    assert node_main_chain.load(target)[2] == hash_of(2)


def test_a_file_that_was_never_written_says_so(tmp_path):
    with pytest.raises(FileNotFoundError, match="fetched from a running node"):
        node_main_chain.load(tmp_path / "absent.txt")


def test_a_blank_line_is_refused_by_its_line_number(tmp_path):
    """Skipping it would shift every height below it by one."""
    target = tmp_path / "hashes.txt"
    target.write_text(f"{hash_of(0)}\n\n{hash_of(2)}\n")

    with pytest.raises(ValueError, match="Line 2"):
        node_main_chain.load(target)


def test_a_line_that_is_not_a_hash_is_refused(tmp_path):
    target = tmp_path / "hashes.txt"
    target.write_text(f"{hash_of(0)}\nnot-a-hash\n")

    with pytest.raises(ValueError, match="Line 2"):
        node_main_chain.load(target)


def test_upper_case_in_the_file_is_read_as_lower(tmp_path):
    target = tmp_path / "hashes.txt"
    target.write_text(f"{hash_of(3).upper()}\n")

    assert node_main_chain.load(target) == [hash_of(3)]


def test_the_configured_file_is_read_when_none_is_given(node, temporary_database_dir):
    node_main_chain.dump(node=node, verbose=False)

    assert node_main_chain.load() == [hash_of(h) for h in range(TOP + 1)]


# --- the command line -------------------------------------------------------


def test_the_command_line_writes_the_file(chain_node, tmp_path):
    target = tmp_path / "hashes.txt"

    status = node_main_chain.main(
        ["--url", chain_node.url, "--cookie", str(chain_node.cookie),
         "--out", str(target), "-q"]
    )

    assert status == 0
    assert node_main_chain.load(target) == [hash_of(h) for h in range(TOP + 1)]


def test_the_command_line_passes_on_what_it_was_given(chain_node, monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(
        node_main_chain, "dump", lambda **options: seen.update(options) or _dumped()
    )

    node_main_chain.main(
        ["--url", chain_node.url, "--cookie", str(chain_node.cookie),
         "--out", str(tmp_path / "hashes.txt"), "--top-height", "4", "--batch", "7"]
    )

    assert seen["top_height"] == 4
    assert seen["batch"] == 7
    assert seen["path"] == str(tmp_path / "hashes.txt")
    assert seen["verbose"] is True


def test_the_command_line_can_be_quiet(chain_node, tmp_path, capsys):
    node_main_chain.main(
        ["--url", chain_node.url, "--cookie", str(chain_node.cookie),
         "--out", str(tmp_path / "hashes.txt"), "-q"]
    )

    assert capsys.readouterr().out == ""


def test_a_node_that_cannot_be_reached_is_reported_and_not_raised(
    chain_node, tmp_path, capsys
):
    """A tool run by hand reports the problem; it does not print a traceback."""
    url = chain_node.url
    chain_node.stop()

    status = node_main_chain.main(
        ["--url", url, "--cookie", str(chain_node.cookie),
         "--out", str(tmp_path / "hashes.txt"), "-q"]
    )

    assert status == 1
    assert "NodeUnreachable" in capsys.readouterr().err


def test_a_missing_cookie_is_reported_the_same_way(tmp_path, capsys):
    status = node_main_chain.main(["--cookie", str(tmp_path / ".cookie"), "-q"])

    assert status == 1
    assert "not running" in capsys.readouterr().err


def test_an_unusable_batch_is_reported(chain_node, tmp_path, capsys):
    status = node_main_chain.main(
        ["--url", chain_node.url, "--cookie", str(chain_node.cookie),
         "--out", str(tmp_path / "hashes.txt"), "--batch", "0"]
    )

    assert status == 1
    assert "at least one height" in capsys.readouterr().err


def test_an_unknown_argument_is_refused(chain_node):
    with pytest.raises(SystemExit) as exit_code:
        node_main_chain.main(["--no-such-option"])

    assert exit_code.value.code == 2


def _dumped() -> node_main_chain.Dump:
    return node_main_chain.Dump(
        path=Path("hashes.txt"), hashes=0, top_height=0, seconds=0.0
    )
