"""Tests for talking to a node over JSON-RPC.

No real node takes part. The stand-in server answers the calls, so what is
checked here is the conversation: where the credential is looked for, how calls
are batched, how replies are put back into the order they were asked in, and
whether each way of failing is reported as itself.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from conftest import NodeFault
from datagen import node_rpc


@pytest.fixture
def counting_node(fake_node):
    """A stand-in node answering ``getblockhash`` with the height asked for."""
    fake_node.answers["getblockcount"] = lambda _: 7
    fake_node.answers["getblockhash"] = lambda params: f"hash-of-{params[0]}"
    return fake_node


def connect(fake_node, **options) -> node_rpc.Node:
    return node_rpc.Node(fake_node.url, cookie=fake_node.cookie, **options)


# --- the configuration file -------------------------------------------------


def test_top_level_settings_are_read(tmp_path):
    conf = tmp_path / "bitcoin.conf"
    conf.write_text("datadir=/srv/bitcoin\n  server = 1  \n\n# a comment\n")

    assert node_rpc.read_conf(conf) == {"datadir": "/srv/bitcoin", "server": "1"}


def test_a_comment_after_a_setting_is_dropped(tmp_path):
    conf = tmp_path / "bitcoin.conf"
    conf.write_text("datadir=/srv/bitcoin   # the external drive\n")

    assert node_rpc.read_conf(conf)["datadir"] == "/srv/bitcoin"


def test_reading_stops_at_the_first_network_section(tmp_path):
    """A value under [test] is a different setting that happens to share a name."""
    conf = tmp_path / "bitcoin.conf"
    conf.write_text("datadir=/srv/bitcoin\n[test]\ndatadir=/srv/testnet\n")

    assert node_rpc.read_conf(conf) == {"datadir": "/srv/bitcoin"}


def test_a_value_may_contain_an_equals_sign(tmp_path):
    conf = tmp_path / "bitcoin.conf"
    conf.write_text("rpcauth=user:salt=hash\n")

    assert node_rpc.read_conf(conf) == {"rpcauth": "user:salt=hash"}


def test_a_missing_configuration_file_is_no_settings(tmp_path):
    assert node_rpc.read_conf(tmp_path / "absent.conf") == {}


def test_an_unreadable_configuration_file_is_no_settings(tmp_path):
    """The file is optional, so being unable to read it leaves the defaults."""
    assert node_rpc.read_conf(tmp_path) == {}


# --- finding the cookie -----------------------------------------------------


def test_an_explicit_cookie_is_used_as_given(tmp_path):
    path, source = node_rpc.cookie_path(path=tmp_path / "somewhere" / ".cookie")

    assert path == tmp_path / "somewhere" / ".cookie"
    assert source == "the location given"


def test_a_given_data_directory_holds_the_cookie(tmp_path):
    path, source = node_rpc.cookie_path(datadir=tmp_path)

    assert path == tmp_path / node_rpc.COOKIE_NAME
    assert "data directory given" in source


def test_the_environment_names_the_data_directory(monkeypatch, tmp_path):
    monkeypatch.setenv(node_rpc.DATADIR_VARIABLE, str(tmp_path))

    path, source = node_rpc.cookie_path()

    assert path == tmp_path / node_rpc.COOKIE_NAME
    assert node_rpc.DATADIR_VARIABLE in source


def test_an_explicit_cookie_beats_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv(node_rpc.DATADIR_VARIABLE, str(tmp_path / "ignored"))

    path, _ = node_rpc.cookie_path(path=tmp_path / "wanted")

    assert path == tmp_path / "wanted"


def test_the_configuration_file_names_the_cookie_outright(monkeypatch, tmp_path):
    monkeypatch.delenv(node_rpc.DATADIR_VARIABLE, raising=False)
    conf = tmp_path / "bitcoin.conf"
    conf.write_text(f"datadir={tmp_path}\nrpccookiefile=/run/bitcoin/.cookie\n")

    path, source = node_rpc.cookie_path(conf=conf)

    assert path == Path("/run/bitcoin/.cookie")
    assert str(conf) in source


def test_a_relative_cookie_setting_is_under_the_data_directory(monkeypatch, tmp_path):
    monkeypatch.delenv(node_rpc.DATADIR_VARIABLE, raising=False)
    conf = tmp_path / "bitcoin.conf"
    conf.write_text(f"datadir={tmp_path}\nrpccookiefile=auth/.cookie\n")

    path, _ = node_rpc.cookie_path(conf=conf)

    assert path == tmp_path / "auth" / ".cookie"


def test_the_data_directory_from_the_configuration_file_is_used(monkeypatch, tmp_path):
    monkeypatch.delenv(node_rpc.DATADIR_VARIABLE, raising=False)
    conf = tmp_path / "bitcoin.conf"
    conf.write_text(f"datadir={tmp_path}/chain\n")

    path, source = node_rpc.cookie_path(conf=conf)

    assert path == tmp_path / "chain" / node_rpc.COOKIE_NAME
    assert "datadir in" in source


def test_nothing_configured_falls_back_to_the_default_directory(monkeypatch, tmp_path):
    monkeypatch.delenv(node_rpc.DATADIR_VARIABLE, raising=False)

    path, source = node_rpc.cookie_path(conf=tmp_path / "absent.conf")

    assert path == node_rpc.DEFAULT_DATADIR / node_rpc.COOKIE_NAME
    assert source == "the default data directory"


def test_the_environment_can_name_the_configuration_file(monkeypatch, tmp_path):
    monkeypatch.delenv(node_rpc.DATADIR_VARIABLE, raising=False)
    conf = tmp_path / "elsewhere.conf"
    conf.write_text(f"datadir={tmp_path}/chain\n")
    monkeypatch.setenv(node_rpc.CONF_VARIABLE, str(conf))

    path, _ = node_rpc.cookie_path()

    assert path == tmp_path / "chain" / node_rpc.COOKIE_NAME


# --- reading the cookie -----------------------------------------------------


def test_a_cookie_is_a_user_and_a_password(tmp_path):
    cookie = tmp_path / ".cookie"
    cookie.write_text("__cookie__:9f3a\n")

    assert node_rpc.read_cookie(cookie) == ("__cookie__", "9f3a")


def test_a_password_containing_a_colon_stays_whole(tmp_path):
    cookie = tmp_path / ".cookie"
    cookie.write_text("user:a:b:c")

    assert node_rpc.read_cookie(cookie) == ("user", "a:b:c")


def test_a_missing_cookie_reports_a_node_that_is_not_running(tmp_path):
    with pytest.raises(node_rpc.NodeUnreachable, match="not running"):
        node_rpc.read_cookie(tmp_path / ".cookie")


def test_an_unreadable_cookie_is_reported_as_unreachable(tmp_path):
    with pytest.raises(node_rpc.NodeUnreachable, match="cannot read"):
        node_rpc.read_cookie(tmp_path)


def test_a_file_that_is_not_a_credential_is_refused(tmp_path):
    cookie = tmp_path / ".cookie"
    cookie.write_text("just some text\n")

    with pytest.raises(node_rpc.RpcError, match="not an authentication cookie"):
        node_rpc.read_cookie(cookie)


# --- the address ------------------------------------------------------------


def test_the_address_is_taken_apart(fake_node):
    node = connect(fake_node)

    assert node.host == "127.0.0.1"
    assert node.port == fake_node.port


def test_the_environment_names_the_node(monkeypatch, fake_node):
    monkeypatch.setenv(node_rpc.URL_VARIABLE, fake_node.url)

    node = node_rpc.Node(cookie=fake_node.cookie)

    assert node.url == fake_node.url


def test_the_default_address_is_used_when_nothing_says_otherwise(monkeypatch, fake_node):
    monkeypatch.delenv(node_rpc.URL_VARIABLE, raising=False)

    node = node_rpc.Node(cookie=fake_node.cookie)

    assert node.url == node_rpc.DEFAULT_URL


def test_an_address_without_a_port_uses_the_default_port(fake_node):
    node = node_rpc.Node("http://10.0.0.5", cookie=fake_node.cookie)

    assert (node.host, node.port) == ("10.0.0.5", node_rpc.DEFAULT_PORT)


def test_where_the_credential_came_from_is_reported(fake_node):
    node = connect(fake_node)

    assert node.cookie_source == "the location given"
    assert node.cookie == fake_node.cookie


# --- calls ------------------------------------------------------------------


def test_one_call_returns_its_result(counting_node):
    with connect(counting_node) as node:
        assert node.call("getblockcount") == 7


def test_parameters_are_passed_through(counting_node):
    with connect(counting_node) as node:
        assert node.call("getblockhash", 3) == "hash-of-3"


def test_many_calls_travel_as_one_request(counting_node):
    with connect(counting_node) as node:
        results = node.batch("getblockhash", [[0], [1], [2]])

    assert results == ["hash-of-0", "hash-of-1", "hash-of-2"]
    assert len(counting_node.requests) == 1


def test_results_come_back_in_the_order_asked(counting_node):
    """A node may answer a batch in any order; the identifier is what binds."""
    counting_node.shuffle = True

    with connect(counting_node) as node:
        results = node.batch("getblockhash", [[0], [1], [2]])

    assert results == ["hash-of-0", "hash-of-1", "hash-of-2"]


def test_an_empty_batch_asks_the_node_nothing(counting_node):
    with connect(counting_node) as node:
        assert node.batch("getblockhash", []) == []

    assert counting_node.requests == []


def test_amounts_keep_their_last_satoshi(fake_node):
    """A float would round the value; the node's own digits are what matter."""
    fake_node.answers["getbalance"] = lambda _: 20999999.97690000

    with connect(fake_node) as node:
        assert node.call("getbalance") == Decimal("20999999.9769")


def test_one_connection_serves_many_calls(counting_node):
    with connect(counting_node) as node:
        node.call("getblockcount")
        node.call("getblockcount")
        node.call("getblockcount")

    assert counting_node.connections == 1


# --- failures ---------------------------------------------------------------


def test_a_refused_call_names_the_method_and_the_reason(fake_node):
    def refuse(_):
        raise NodeFault("Block height out of range")

    fake_node.answers["getblockhash"] = refuse

    with connect(fake_node) as node:
        with pytest.raises(node_rpc.RpcError, match="getblockhash.*out of range"):
            node.call("getblockhash", 10**9)


def test_an_unknown_method_is_refused(fake_node):
    with connect(fake_node) as node:
        with pytest.raises(node_rpc.RpcError, match="Method not found"):
            node.call("getnothing")


def test_a_dropped_reply_is_noticed(counting_node):
    counting_node.drop = 1

    with connect(counting_node) as node:
        with pytest.raises(node_rpc.RpcError, match="3 'getblockhash' calls were sent"):
            node.batch("getblockhash", [[0], [1], [2]])


def test_two_replies_with_one_identifier_are_refused(fake_node):
    fake_node.body = json.dumps(
        [{"id": 0, "result": "a", "error": None}, {"id": 0, "result": "b", "error": None}]
    )

    with connect(fake_node) as node:
        with pytest.raises(node_rpc.RpcError, match="two replies"):
            node.batch("getblockhash", [[0], [1]])


def test_an_identifier_that_was_never_sent_is_refused(fake_node):
    fake_node.body = json.dumps([{"id": 9, "result": "a", "error": None}])

    with connect(fake_node) as node:
        with pytest.raises(node_rpc.RpcError, match=r"only 0\.\.0"):
            node.call("getblockhash", 0)


def test_an_identifier_that_is_not_a_number_is_refused(fake_node):
    fake_node.body = json.dumps([{"id": "first", "result": "a", "error": None}])

    with connect(fake_node) as node:
        with pytest.raises(node_rpc.RpcError, match="not one of the numbers sent"):
            node.call("getblockhash", 0)


def test_a_single_reply_to_a_batch_is_refused(fake_node):
    fake_node.body = json.dumps({"id": 0, "result": "a", "error": None})

    with connect(fake_node) as node:
        with pytest.raises(node_rpc.RpcError, match="not a list of replies"):
            node.call("getblockhash", 0)


def test_a_reply_that_is_not_an_object_is_refused(fake_node):
    fake_node.body = json.dumps(["a"])

    with connect(fake_node) as node:
        with pytest.raises(node_rpc.RpcError, match="not an object"):
            node.call("getblockhash", 0)


def test_a_node_still_loading_its_index_is_reported_as_such(fake_node):
    fake_node.status = node_rpc.LOADING_STATUS
    fake_node.body = "Loading block index..."

    with connect(fake_node) as node:
        with pytest.raises(node_rpc.NodeLoading, match="loading the block index"):
            node.call("getblockcount")


def test_another_http_status_quotes_what_came_back(fake_node):
    fake_node.status = 500
    fake_node.body = "Internal error"

    with connect(fake_node) as node:
        with pytest.raises(node_rpc.RpcError, match="HTTP 500.*Internal error"):
            node.call("getblockcount")


def test_an_answer_that_is_not_json_is_refused(fake_node):
    fake_node.body = "<html>not json</html>"

    with connect(fake_node) as node:
        with pytest.raises(node_rpc.RpcError, match="not JSON"):
            node.call("getblockcount")


def test_a_node_that_does_not_answer_in_time_is_reported_as_busy(counting_node):
    counting_node.delay = 0.3

    with connect(counting_node, timeout=0.05) as node:
        with pytest.raises(node_rpc.NodeSilent, match="listening but busy"):
            node.call("getblockcount")


def test_nothing_listening_is_reported_as_unreachable(counting_node):
    node = connect(counting_node)
    counting_node.stop()

    with pytest.raises(node_rpc.NodeUnreachable, match="cannot reach a node"):
        node.call("getblockcount")


def test_a_failed_call_leaves_no_connection_behind(counting_node):
    """A socket in an unknown state is not reused; the next call opens its own."""
    counting_node.delay = 0.3
    with connect(counting_node, timeout=0.05) as node:
        with pytest.raises(node_rpc.NodeSilent):
            node.call("getblockcount")
        counting_node.delay = 0.0
        assert node.call("getblockcount") == 7

    assert counting_node.connections == 2


def test_closing_twice_is_harmless(counting_node):
    with connect(counting_node) as node:
        node.call("getblockcount")

        node.close()
        node.close()

        assert node.call("getblockcount") == 7
