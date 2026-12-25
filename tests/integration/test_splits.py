"""Leakage checks on the built dataset. Skipped until the dataset exists."""

from collections import defaultdict
from itertools import combinations
from pathlib import Path

import pytest

pq = pytest.importorskip("pyarrow.parquet")

from prguard.data.dedup import signature  # noqa: E402

DATA = Path(__file__).parents[2] / "data" / "processed"
SPLITS = ("train", "val", "test")

pytestmark = pytest.mark.skipif(
    not all((DATA / f"{s}.parquet").exists() for s in SPLITS), reason="dataset not built"
)


@pytest.fixture(scope="module")
def data() -> dict[str, list[dict]]:
    return {s: pq.read_table(DATA / f"{s}.parquet").to_pylist() for s in SPLITS}


@pytest.mark.parametrize("key", ["repo_group", "pair_id", "id"])
def test_no_overlap(data: dict[str, list[dict]], key: str) -> None:
    for a, b in combinations(SPLITS, 2):
        assert not {r[key] for r in data[a] if r[key]} & {r[key] for r in data[b] if r[key]}


def test_no_near_duplicate_across_splits(data: dict[str, list[dict]]) -> None:
    from datasketch import MinHashLSH

    index = MinHashLSH(threshold=0.9, num_perm=128)
    exact: dict[str, set[str]] = defaultdict(set)
    for row in data["train"]:
        digest, minhash = signature(row["code"])
        exact[digest].add("train")
        index.insert(row["id"], minhash)
    for split in ("val", "test"):
        for row in data[split]:
            digest, minhash = signature(row["code"])
            assert not exact.get(digest)
            assert not index.query(minhash), row["id"]


def test_pairs_are_complete(data: dict[str, list[dict]]) -> None:
    for split in SPLITS:
        labels: dict[str, list[int]] = defaultdict(list)
        for row in data[split]:
            if row["pair_id"]:
                labels[row["pair_id"]].append(row["label"])
        assert all(sorted(v) == [0, 1] for v in labels.values())
