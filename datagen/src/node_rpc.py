"""Ask a running Bitcoin node something over its JSON-RPC interface.

Authentication uses the cookie the node writes when it starts and removes when
it stops. A missing cookie therefore means the node is not running, which is a
different problem from a wrong password, and is reported as such. The cookie
sits in the data directory, found the way the node itself finds it: an explicit
location first, then the environment, then the settings in the configuration
file, then the default directory.

Calls are batched and sent over one connection that stays open. One question per
block is one round trip per block otherwise, and there are over nine hundred
thousand of them.

Four failures are told apart, because each needs something different from
whoever is reading: nothing is listening on the address, the node is listening
but did not answer in time, the node is up but still loading its block index,
and the node answered that the call itself failed. A connection is dropped when
any of the first three happens, so the next call starts a fresh one rather than
reusing a socket in an unknown state.

Amounts arrive as decimal strings and are decoded as ``Decimal``. Parsing them
as floats would lose satoshi, and the point of asking the node is to compare its
answer with one computed here.
"""
from __future__ import annotations

import base64
import http.client
import json
import os
from decimal import Decimal
from pathlib import Path
from typing import Any, Sequence
from urllib.parse import urlparse

URL_VARIABLE = "DATAGEN_NODE_URL"
DATADIR_VARIABLE = "DATAGEN_BITCOIN_DATADIR"
CONF_VARIABLE = "BITCOIN_CONF"

DEFAULT_URL = "http://127.0.0.1:8332"
DEFAULT_DATADIR = Path.home() / ".bitcoin"
DEFAULT_CONF = DEFAULT_DATADIR / "bitcoin.conf"
DEFAULT_PORT = 8332
COOKIE_NAME = ".cookie"

# A node in initial block download holds the chain lock while it validates a
# block, so a chain call can queue behind it for minutes with nothing wrong.
DEFAULT_TIMEOUT = 300

# What the node answers while it is still loading the block index.
LOADING_STATUS = 503
OK_STATUS = 200

# How much of an unexpected response body to quote back.
PREVIEW_CHARACTERS = 200


class RpcError(Exception):
    """A call to the node did not produce a result."""


class NodeUnreachable(RpcError):
    """Nothing is listening, or the node is not running at all."""


class NodeSilent(RpcError):
    """The node is listening but did not answer within the timeout."""


class NodeLoading(RpcError):
    """The node is up but not yet serving chain queries."""


class Node:
    """An open connection to a node, authenticated with its cookie.

    Raises:
        NodeUnreachable: the cookie is missing, so the node is not running.
        RpcError: the cookie file holds something that is not a credential.
    """

    def __init__(
        self,
        url: str | None = None,
        *,
        cookie: str | Path | None = None,
        datadir: str | Path | None = None,
        conf: str | Path | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self.url = str(url or os.environ.get(URL_VARIABLE) or DEFAULT_URL)
        address = urlparse(self.url)
        self.host = address.hostname or "127.0.0.1"
        self.port = address.port or DEFAULT_PORT
        self.timeout = timeout
        self.cookie, self.cookie_source = cookie_path(
            path=cookie, datadir=datadir, conf=conf
        )
        user, password = read_cookie(self.cookie)
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self._headers = {
            "Content-Type": "application/json",
            "Authorization": f"Basic {token}",
        }
        self._connection: http.client.HTTPConnection | None = None

    def __enter__(self) -> "Node":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def call(self, method: str, *params: Any) -> Any:
        """Make one call and return its result."""
        return self.batch(method, [list(params)])[0]

    def batch(self, method: str, params_list: Sequence[Sequence[Any]]) -> list[Any]:
        """Make many calls of one method in a single request.

        Results come back in the order the calls were given, whatever order the
        node answered them in.
        """
        if not params_list:
            return []
        requests = [
            {"jsonrpc": "1.0", "id": number, "method": method, "params": list(params)}
            for number, params in enumerate(params_list)
        ]
        answers = self._post(json.dumps(requests))
        return _in_order(answers, len(requests), method)

    def close(self) -> None:
        """Drop the connection. Another call opens a new one."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def _post(self, body: str) -> Any:
        connection = self._connection
        if connection is None:
            connection = http.client.HTTPConnection(
                self.host, self.port, timeout=self.timeout
            )
            self._connection = connection
        try:
            connection.request("POST", "/", body, self._headers)
            response = connection.getresponse()
            payload = response.read()
        except TimeoutError as error:
            self.close()
            raise NodeSilent(
                f"no answer from {self.url} within {self.timeout}s. The RPC server "
                f"is listening but busy: a node validating blocks holds the chain "
                f"lock, so chain calls queue behind it. Wait for the sync to "
                f"finish, or allow more time."
            ) from error
        except OSError as error:
            self.close()
            raise NodeUnreachable(
                f"cannot reach a node at {self.url}: {error}. Nothing is listening "
                f"there. bitcoin-qt only serves RPC with server=1 in its "
                f"configuration file; check the port it was told to listen on."
            ) from error

        if response.status == LOADING_STATUS:
            self.close()
            raise NodeLoading(
                f"the node at {self.url} answered HTTP {LOADING_STATUS}, which it "
                f"does while loading the block index. Try again once it has "
                f"finished starting up."
            )
        if response.status != OK_STATUS:
            raise RpcError(
                f"the node at {self.url} answered HTTP {response.status}: "
                f"{payload[:PREVIEW_CHARACTERS]!r}"
            )
        try:
            return json.loads(payload, parse_float=Decimal)
        except json.JSONDecodeError as error:
            raise RpcError(
                f"the node at {self.url} answered with something that is not JSON: "
                f"{payload[:PREVIEW_CHARACTERS]!r}"
            ) from error


def cookie_path(
    *,
    path: str | Path | None = None,
    datadir: str | Path | None = None,
    conf: str | Path | None = None,
) -> tuple[Path, str]:
    """Where the authentication cookie is, and how that was decided.

    The second half of the pair names the source, so a connection to the wrong
    node can be recognised from what it reports rather than guessed at.
    """
    if path is not None:
        return Path(path), "the location given"
    if datadir is not None:
        return Path(datadir) / COOKIE_NAME, "the data directory given"

    configured = os.environ.get(DATADIR_VARIABLE)
    if configured:
        return Path(configured) / COOKIE_NAME, f"${DATADIR_VARIABLE}"

    conf_path = Path(conf or os.environ.get(CONF_VARIABLE) or DEFAULT_CONF)
    settings = read_conf(conf_path)
    directory = Path(settings.get("datadir") or DEFAULT_DATADIR)
    if "rpccookiefile" in settings:
        cookie = Path(settings["rpccookiefile"])
        if not cookie.is_absolute():
            cookie = directory / cookie
        return cookie, f"rpccookiefile in {conf_path}"
    if "datadir" in settings:
        return directory / COOKIE_NAME, f"datadir in {conf_path}"
    return DEFAULT_DATADIR / COOKIE_NAME, "the default data directory"


def read_conf(path: str | Path) -> dict[str, str]:
    """Top-level settings from a node configuration file.

    A missing or unreadable file is no setting at all rather than an error: the
    file is optional, and the defaults are then the answer.
    """
    settings: dict[str, str] = {}
    try:
        text = Path(path).read_text()
    except OSError:
        return settings
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        # Reading stops at the first network section. The two settings wanted
        # here are top-level only, so a value found under [main] or [test] would
        # be a different setting with the same name.
        if line.startswith("["):
            break
        if "=" in line:
            key, value = line.split("=", 1)
            settings[key.strip()] = value.strip()
    return settings


def read_cookie(path: str | Path) -> tuple[str, str]:
    """The user and password from a cookie file.

    Raises:
        NodeUnreachable: no cookie, so there is no node to talk to.
        RpcError: the file exists but holds no credential.
    """
    cookie = Path(path)
    try:
        text = cookie.read_text().strip()
    except FileNotFoundError:
        raise NodeUnreachable(
            f"no authentication cookie at {cookie}. The node writes it when it "
            f"starts and removes it when it stops, so either it is not running, "
            f"or it is running without its RPC server, or its data directory is "
            f"somewhere else. bitcoind serves RPC by default; bitcoin-qt needs "
            f"server=1 in its configuration file."
        ) from None
    except OSError as error:
        raise NodeUnreachable(
            f"cannot read the authentication cookie at {cookie}: {error}"
        ) from error
    if ":" not in text:
        raise RpcError(
            f"{cookie} does not hold a user:password pair, so it is not an "
            f"authentication cookie. Something else is at that location."
        )
    user, password = text.split(":", 1)
    return user, password


def _in_order(answers: Any, count: int, method: str) -> list[Any]:
    """Sort a batch reply back into the order the calls were made in.

    A node may answer a batch in any order, so the position of a reply is not
    the position of its call; the identifier sent with each one is.
    """
    if not isinstance(answers, list):
        raise RpcError(
            f"{count} '{method}' calls were sent as a batch, and the answer was "
            f"not a list of replies: {str(answers)[:PREVIEW_CHARACTERS]}"
        )
    if len(answers) != count:
        raise RpcError(
            f"{count} '{method}' calls were sent and {len(answers)} replies came "
            f"back, so a call was dropped or answered twice."
        )

    results: list[Any] = [_MISSING] * count
    for answer in answers:
        if not isinstance(answer, dict):
            raise RpcError(
                f"a reply to '{method}' was not an object: "
                f"{str(answer)[:PREVIEW_CHARACTERS]}"
            )
        number = answer.get("id")
        if not isinstance(number, int) or isinstance(number, bool):
            raise RpcError(
                f"a reply to '{method}' carried the identifier {number!r}, which "
                f"is not one of the numbers sent."
            )
        if not 0 <= number < count:
            raise RpcError(
                f"a reply to '{method}' carried the identifier {number}, and only "
                f"0..{count - 1} were sent."
            )
        if answer.get("error"):
            raise RpcError(f"the node refused '{method}': {answer['error']}")
        if results[number] is not _MISSING:
            raise RpcError(
                f"two replies to '{method}' carried the identifier {number}, so "
                f"which result belongs to that call is unknown."
            )
        results[number] = answer.get("result")

    unanswered = [number for number, result in enumerate(results) if result is _MISSING]
    if unanswered:
        raise RpcError(
            f"{len(unanswered)} of {count} '{method}' calls went unanswered, "
            f"starting at {unanswered[0]}."
        )
    return results


class _Missing:
    """A slot in a batch result that no reply has filled yet.

    ``None`` cannot do this job: it is a valid result, which is how a reply that
    never arrived would pass for one that did.
    """

    def __repr__(self) -> str:
        return "<no reply>"


_MISSING = _Missing()
