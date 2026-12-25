"""The interface every bug detector implements."""

from collections.abc import Sequence
from typing import Protocol

from prguard.diff.extract import ChangedFunction


class Detector(Protocol):
    version: str

    def score(self, functions: Sequence[ChangedFunction]) -> list[float]:
        """Return one bug likelihood in [0, 1] per function."""
        ...
