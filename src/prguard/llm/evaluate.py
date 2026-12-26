"""Score the model's replies on labelled functions."""

import ast
import json
import textwrap
from collections import Counter
from collections.abc import Sequence
from typing import Any

from pydantic import ValidationError

from prguard.data.code import changed_line_numbers
from prguard.llm.prompts import parse_finding
from prguard.schemas import Finding

Row = dict[str, Any]


def read_reply(reply: str, code: str) -> Finding | None:
    try:
        return parse_finding(reply, code)
    except ValidationError:
        return None


def _strict_json(reply: str) -> bool:
    try:
        json.loads(reply)
    except (ValueError, RecursionError):
        return False
    return True


def _unfenced(reply: str) -> str:
    """The reply without a surrounding Markdown code fence."""
    text = reply.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text[3:-3].removeprefix("json").strip()
    return text


def _parses(code: str) -> bool:
    try:
        ast.parse(textwrap.dedent(code))
    except (SyntaxError, ValueError, RecursionError):
        return False
    return True


def _share(flags: Sequence[bool]) -> float | None:
    return sum(flags) / len(flags) if flags else None


def score(rows: Sequence[Row], replies: Sequence[str]) -> dict[str, Any]:
    """An unreadable reply counts as "no bug reported": the user would see nothing."""
    findings = [read_reply(reply, row["code"]) for row, reply in zip(rows, replies, strict=True)]
    reported = [f is not None and f.has_bug for f in findings]
    pairs = list(zip(rows, findings, reported, strict=True))

    true_positives = sum(r and row["label"] == 1 for row, _, r in pairs)
    positives = sum(row["label"] for row in rows)
    precision = true_positives / sum(reported) if any(reported) else None
    recall = true_positives / positives if positives else None

    exact, near, parses, matches = [], [], [], []
    for row, finding, is_reported in pairs:
        if row["label"] != 1:
            continue
        lines = row["bug_lines"] or changed_line_numbers(row["code"], row["fixed_code"])
        line = finding.line if finding is not None and is_reported else None
        exact.append(line is not None and line in lines)
        near.append(line is not None and any(abs(line - true) <= 2 for true in lines))
    for row, finding, is_reported in pairs:
        if finding is None or not is_reported or not finding.fixed_function:
            continue
        parses.append(_parses(finding.fixed_function))
        if row["label"] == 1 and row["fixed_code"]:
            matches.append(finding.fixed_function.strip() == row["fixed_code"].strip())

    return {
        "n": len(rows),
        "buggy": positives,
        "valid_json_rate": _share([f is not None for f in findings]),  # usable replies
        "strict_json_rate": _share([_strict_json(reply) for reply in replies]),
        "unfenced_json_rate": _share([_strict_json(_unfenced(reply)) for reply in replies]),
        "unfenced_schema_rate": _share(
            [
                read_reply(_unfenced(reply), row["code"]) is not None
                for row, reply in zip(rows, replies, strict=True)
            ]
        ),
        "precision": precision,
        "recall": recall,
        "f1": 2 * true_positives / (sum(reported) + positives) if reported and positives else None,
        "false_alarm_rate": _share([r for row, _, r in pairs if row["label"] == 0]),
        "line_exact_over_buggy": _share(exact),
        "line_within_2_over_buggy": _share(near),
        "fix_parses_rate": _share(parses),
        "fix_matches_reference_rate": _share(matches),
        "reported_types": dict(
            Counter(f.bug_type.value for f in findings if f is not None and f.has_bug)
        ),
    }


def by_source(rows: Sequence[Row], replies: Sequence[str]) -> dict[str, Any]:
    """Mined, synthetic and BugsInPy separately, never only combined.

    The clean functions without a partner are scored on their own: only their false alarm rate
    means anything.
    """
    result = {}
    for source in ("mined", "synthetic", "bugsinpy", "clean"):
        chosen = [(r, x) for r, x in zip(rows, replies, strict=True) if r["source"] == source]
        if chosen:
            result[source] = score([r for r, _ in chosen], [x for _, x in chosen])
    return result
