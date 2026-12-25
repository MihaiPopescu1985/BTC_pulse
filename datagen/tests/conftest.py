"""Shared test fixtures for datagen.

Tests here run without a Bitcoin node, without the SQLite databases and without
network access. Anything that needs one of those is either given a temporary
file built by the test itself, or is not tested here.
"""
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    """Directory holding small, hand-written sample datasets."""
    return FIXTURES_DIR


@pytest.fixture
def write_json(tmp_path: Path):
    """Write a payload to a temporary JSON file and return its path.

    Takes the payload as text, not as an object, so a test can hand over
    malformed JSON on purpose.
    """
    def _write(name: str, text: str) -> Path:
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return path

    return _write


@pytest.fixture
def temporary_database_dir(monkeypatch, tmp_path) -> Path:
    """Point the configured database directory at a temporary one.

    Also stubs out the thermal guard: there is no drive to protect here, and a
    real sensor reading would make the tests depend on the machine.
    """
    from datagen import paths, thermal_guard

    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path))
    monkeypatch.setattr(thermal_guard, "wait_until_cool", lambda **_: None)
    return tmp_path


def block_hash(number: int) -> bytes:
    """A block or transaction hash standing in for a real one."""
    return number.to_bytes(32, "big")


@pytest.fixture
def block_database(temporary_database_dir):
    """Build a block database from ``(block number, block time, amounts)`` rows.

    Each amount becomes one transaction with a single output of that value, so
    a transaction's total output value is the amount itself.
    """
    import os
    import sqlite3

    from datagen.block_database import SCHEMA

    def _write(name: str, blocks):
        path = temporary_database_dir / name
        transactions = 0
        connection = sqlite3.connect(path)
        try:
            for table in SCHEMA:
                connection.execute(table)
            for number, when, amounts in blocks:
                block_id = connection.execute(
                    "INSERT INTO block (hash, prev_hash, time, bits, size, coinbase) "
                    "VALUES (?, ?, ?, 1, 1, X'')",
                    (block_hash(number), bytes(32), when),
                ).lastrowid
                for amount in amounts:
                    transactions += 1
                    tx_hash = block_hash(1_000_000 + transactions)
                    connection.execute(
                        "INSERT INTO tx VALUES (?, ?, ?, 1, 4)",
                        (transactions, block_id, tx_hash),
                    )
                    connection.execute(
                        "INSERT INTO out VALUES (?, 0, ?, X'AB')",
                        (transactions, amount),
                    )
            connection.commit()
        finally:
            connection.close()
        os.chmod(path, 0o444)
        return path

    return _write


@pytest.fixture
def chain(temporary_database_dir):
    """Record which blocks are on the main chain, and in which database."""
    import sqlite3

    from datagen import paths

    def _write(entries):
        path = paths.chain_db()
        connection = sqlite3.connect(path)
        try:
            connection.execute("DROP TABLE IF EXISTS main_chain")
            connection.execute(
                "CREATE TABLE main_chain (height INTEGER, hash BLOB, db_file TEXT)"
            )
            connection.executemany(
                "INSERT INTO main_chain (height, hash, db_file) VALUES (?, ?, ?)",
                [
                    (index, block_hash(number), db_file)
                    for index, (number, db_file) in enumerate(entries)
                ],
            )
            connection.commit()
        finally:
            connection.close()
        return path

    return _write


class NodeFault(Exception):
    """A call the stand-in node refuses, carrying what goes in the error field."""


@pytest.fixture
def fake_node(tmp_path):
    """A stand-in node answering JSON-RPC on a loopback port.

    The real thing is a Bitcoin node with the whole chain, so what is tested
    here is the conversation rather than the answers: set ``answers[method]`` to
    a function of the parameter list, and make the server misbehave on purpose
    with ``status``, ``body``, ``delay``, ``shuffle`` and ``drop``. ``requests``
    holds everything it was sent and ``connections`` how many it was asked over.
    """
    import http.server
    import json
    import threading
    import time
    from types import SimpleNamespace

    cookie = tmp_path / ".cookie"
    cookie.write_text("user:secret")
    node = SimpleNamespace(
        answers={},
        status=200,
        body=None,
        delay=0.0,
        shuffle=False,
        drop=None,
        requests=[],
        connections=0,
        cookie=cookie,
    )

    def replies(sent):
        items = sent if isinstance(sent, list) else [sent]
        out = []
        for item in items:
            answer = node.answers.get(item["method"])
            if answer is None:
                error = {"code": -32601, "message": f"Method not found: {item['method']}"}
                out.append({"id": item["id"], "result": None, "error": error})
                continue
            try:
                result = answer(item.get("params", []))
            except NodeFault as fault:
                out.append(
                    {"id": item["id"], "result": None,
                     "error": {"code": -1, "message": str(fault)}}
                )
                continue
            out.append({"id": item["id"], "result": result, "error": None})
        if node.shuffle:
            out.reverse()
        if node.drop is not None:
            del out[node.drop]
        return out

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"   # so a connection can be reused
        # Headers and body go out as two writes, which without this costs a
        # delayed acknowledgement -- 40ms -- on every single call.
        disable_nagle_algorithm = True

        def setup(self):
            node.connections += 1
            super().setup()

        def log_message(self, *_):
            pass

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            sent = json.loads(self.rfile.read(length))
            node.requests.append(sent)
            if node.delay:
                time.sleep(node.delay)
            if node.body is not None:
                payload = node.body.encode()
            else:
                payload = json.dumps(replies(sent)).encode()
            self.send_response(node.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    class Server(http.server.ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, *_):
            """Swallowed: a test that times out on purpose leaves a write to nowhere."""

    server = Server(("127.0.0.1", 0), Handler)
    node.port = server.server_address[1]
    node.url = f"http://127.0.0.1:{node.port}"
    threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    ).start()

    def stop():
        if not getattr(node, "stopped", False):
            node.stopped = True
            server.shutdown()
            server.server_close()

    node.stop = stop
    try:
        yield node
    finally:
        stop()
