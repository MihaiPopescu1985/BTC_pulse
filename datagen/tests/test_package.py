"""Tests for the package itself."""
from __future__ import annotations

import ast
from importlib.metadata import version
from pathlib import Path

PACKAGE_INIT = Path(__file__).resolve().parents[1] / "src" / "__init__.py"


def test_the_package_init_holds_nothing_but_its_docstring():
    """It is not reliably executed, so nothing may depend on it.

    The project directory is named after the import name and sits on
    ``sys.path`` whenever the interpreter starts from the workspace root. The
    directory then wins as a namespace package, this file is never loaded, and
    anything defined here is simply absent -- silently, and only for callers
    started from that one directory. Submodules keep resolving through the
    editable install, so nothing fails loudly enough to be noticed.

    Rather than depend on where the interpreter was started, this file carries
    no code at all. Package metadata is read with ``importlib.metadata``, which
    answers from the installed distribution and needs no import.
    """
    tree = ast.parse(PACKAGE_INIT.read_text(encoding="utf-8"))

    assert len(tree.body) == 1, (
        "datagen/src/__init__.py must contain only its docstring; "
        f"found {len(tree.body)} top-level statements"
    )
    assert isinstance(tree.body[0], ast.Expr), "the only statement must be the docstring"
    assert isinstance(tree.body[0].value, ast.Constant)
    assert isinstance(tree.body[0].value.value, str)


def test_the_version_is_readable_without_importing_the_package():
    assert version("datagen") == "0.1.0"
