"""Group repositories that share commits, then split by group."""

import hashlib
import random
from collections.abc import Iterable

SPLITS = ("train", "val", "test")


class Groups:
    """Union-find over repository names."""

    def __init__(self) -> None:
        self._parent: dict[str, str] = {}

    def find(self, name: str) -> str:
        self._parent.setdefault(name, name)
        while self._parent[name] != name:
            self._parent[name] = self._parent[self._parent[name]]
            name = self._parent[name]
        return name

    def join(self, names: Iterable[str]) -> None:
        names = list(names)
        for other in names[1:]:
            first, second = self.find(names[0]), self.find(other)
            if first != second:
                self._parent[max(first, second)] = min(first, second)


def split_of(group: str, seed: int) -> str:
    digest = hashlib.sha1(f"{seed}:{group}".encode()).hexdigest()
    value = random.Random(digest).random()
    return "train" if value < 0.8 else "val" if value < 0.9 else "test"
