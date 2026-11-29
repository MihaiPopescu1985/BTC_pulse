"""Marking the old implementations during the migration to ``datagen``.

The migration rule is that a piece of functionality stays valid and usable until
a new implementation has taken its place. So the old code is not deleted when
the new one is written -- it is marked, keeps working, and is removed only once
nothing calls it any more.

These markers make that visible in three ways at once: in the source for anyone
reading it, in ``help()`` for anyone inspecting it, and at runtime for anything
that still calls it.

Usage:

    from src.util.obsolete import obsolete, obsolete_module

    @obsolete("datagen.loaders.load_daily_price_json")
    def load_daily_price_json(path=...):
        ...

    # for a script, at the top of the module body
    obsolete_module("datagen.dump_mainchain")

To find everything still marked:

    grep -rn "obsolete" statistics/src/
"""
from __future__ import annotations

import functools
import warnings
from typing import Any, Callable, TypeVar


class ObsoleteWarning(UserWarning):
    """Something replaced by a ``datagen`` implementation was used.

    Deliberately a ``UserWarning`` and not a ``DeprecationWarning``: Python
    ignores ``DeprecationWarning`` by default unless it is raised from
    ``__main__``, which would make the marker silent in exactly the case that
    matters -- a library module still reaching for the old code.
    """


F = TypeVar("F", bound=Callable[..., Any])

_NOTE = "OBSOLETE: replaced by {replacement}. This will be deleted once nothing calls it."


def obsolete(replacement: str) -> Callable[[F], F]:
    """Mark a function as superseded by ``replacement``, naming its new home.

    The function keeps working. Calling it warns, once per call site.
    """
    def decorate(func: F) -> F:
        note = _NOTE.format(replacement=replacement)

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            warnings.warn(
                f"{func.__module__}.{func.__qualname__} is obsolete: use {replacement}.",
                ObsoleteWarning,
                stacklevel=2,
            )
            return func(*args, **kwargs)

        wrapper.__doc__ = f"{note}\n\n{func.__doc__}" if func.__doc__ else note
        wrapper.__obsolete_replacement__ = replacement  # type: ignore[attr-defined]
        return wrapper  # type: ignore[return-value]

    return decorate


def obsolete_module(replacement: str) -> None:
    """Mark a whole module as superseded, for scripts with no useful entry point.

    Call it in the module body. Importing the module warns.
    """
    warnings.warn(
        f"This module is obsolete: use {replacement}.",
        ObsoleteWarning,
        stacklevel=2,
    )
