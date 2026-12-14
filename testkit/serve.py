#!/usr/bin/env python3
"""Serve the workspace for the viewer, without letting a browser cache it.

``python3 -m http.server`` sends neither ``Cache-Control`` nor ``ETag``. With
neither, a browser is entitled to invent an expiry from the file's age and
reuse it without asking, which it does. Editing one module and reloading then
gives a page built from a mixture of old and new files -- and the failure looks
like a bug in the code rather than a stale copy of it.

``no-store`` ends it: every reload fetches every file. Pages is unaffected,
because it sends proper validators and revalidates correctly; this is a
development server and the difference is deliberate.

Usage, from the workspace root::

    python3 testkit/serve.py            # http://127.0.0.1:8000/viewer/
    python3 testkit/serve.py 8080

Loopback only. Nothing here is meant to be reachable from the network.
"""
from __future__ import annotations

import sys
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

HOST = "127.0.0.1"
PORT = 8000


class NoStoreHandler(SimpleHTTPRequestHandler):
    """The stock handler, plus a header telling the browser not to keep anything."""

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store, must-revalidate")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        # One line per request, without the date the stock handler repeats on
        # every line: the useful part is which file was asked for.
        sys.stderr.write(f"{self.address_string()} {format % args}\n")


def main(argv: list[str]) -> int:
    port = int(argv[1]) if len(argv) > 1 else PORT
    root = Path(__file__).resolve().parent.parent
    handler = partial(NoStoreHandler, directory=str(root))
    server = HTTPServer((HOST, port), handler)
    print(f"serving {root} at http://{HOST}:{port}/viewer/  (no-store)", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("", file=sys.stderr)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
