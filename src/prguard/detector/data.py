"""Turn dataset rows into the detector's training examples."""

import random
from collections.abc import Sequence
from typing import Any

from prguard.data.code import changed_line_numbers
from prguard.detector.encoding import Tokenize, encode

Row = dict[str, Any]


def select_sources(rows: Sequence[Row], sources: Sequence[str]) -> list[Row]:
    return [row for row in rows if row["source"] in sources]


def focus_lines(rows: Sequence[Row]) -> dict[str, list[int]]:
    """The lines a PR would show as changed, used to place the truncation window.

    Both halves of a pair get the lines that differ between them. A function without a partner
    gets one line chosen from its id, so that having a window never depends on the label.
    """
    pairs: dict[str, list[Row]] = {}
    for row in rows:
        if row["pair_id"]:
            pairs.setdefault(row["pair_id"], []).append(row)

    focus: dict[str, list[int]] = {}
    for row in rows:
        partners = [r for r in pairs.get(row["pair_id"] or "", []) if r["id"] != row["id"]]
        lines = changed_line_numbers(row["code"], partners[0]["code"]) if partners else []
        if not lines:
            count = row["code"].count("\n") + 1
            lines = [random.Random(row["id"]).randint(1, count)]
        focus[row["id"]] = lines
    return focus


def encode_rows(
    rows: Sequence[Row],
    tokenize: Tokenize,
    prefix: Sequence[int],
    suffix: Sequence[int],
    max_length: int,
    truncation: str,
) -> tuple[list[dict[str, object]], int]:
    """Return one example per row, in order, and how many were cut."""
    if truncation not in ("head", "window"):
        raise ValueError(f"unknown truncation: {truncation}")
    focus = focus_lines(rows) if truncation == "window" else {}
    examples: list[dict[str, object]] = []
    cut = 0
    for row in rows:
        ids, was_cut = encode(
            row["code"], tokenize, prefix, suffix, max_length, focus.get(row["id"], ())
        )
        cut += was_cut
        examples.append({"input_ids": ids, "label": row["label"]})
    return examples, cut


def smoke_subset(rows: Sequence[Row], size: int, seed: int) -> list[Row]:
    """A small random subset holding both labels."""
    rng = random.Random(seed)
    by_label = [[r for r in rows if r["label"] == label] for label in (0, 1)]
    return [row for group in by_label for row in rng.sample(group, min(size // 2, len(group)))]
