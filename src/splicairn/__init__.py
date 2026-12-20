"""Splicairn public API."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .retrieve import Engine

__all__ = ["Engine"]
__version__ = "1.0.0"


def __getattr__(name: str) -> object:
    if name == "Engine":
        from .retrieve import Engine

        return Engine
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
