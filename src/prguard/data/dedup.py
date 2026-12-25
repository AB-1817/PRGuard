"""Remove exact and near duplicate functions before splitting.

A unit is a pair, or a single unpaired function. The two halves of a pair are meant to be
similar, so duplicates are only looked for between units.
"""

import hashlib

from datasketch import MinHash, MinHashLSH

from prguard.data.code import tokens
from prguard.schemas import FunctionSample

_PERMUTATIONS = 128
_SHINGLE = 5


def unit_of(sample: FunctionSample) -> str:
    return sample.pair_id or sample.id


def signature(code: str) -> tuple[str, MinHash]:
    words = tokens(code)
    exact = hashlib.sha1("\x00".join(words).encode()).hexdigest()
    shingles = {
        "\x00".join(words[i : i + _SHINGLE]).encode()
        for i in range(max(1, len(words) - _SHINGLE + 1))
    }
    minhash = MinHash(num_perm=_PERMUTATIONS)
    minhash.update_batch(list(shingles))
    return exact, minhash


def deduplicate(samples: list[FunctionSample], threshold: float) -> list[FunctionSample]:
    """Keep the first unit seen; drop any later unit that resembles a kept one."""
    units: dict[str, list[FunctionSample]] = {}
    for sample in samples:
        units.setdefault(unit_of(sample), []).append(sample)

    index = MinHashLSH(threshold=threshold, num_perm=_PERMUTATIONS)
    hashes: set[str] = set()
    kept: list[FunctionSample] = []
    for name, members in units.items():
        signatures = [signature(member.code) for member in members]
        if any(exact in hashes or index.query(minhash) for exact, minhash in signatures):
            continue
        for position, (exact, minhash) in enumerate(signatures):
            hashes.add(exact)
            index.insert(f"{name}:{position}", minhash)
        kept.extend(members)
    return kept
