"""Placeholder detector used until the trained model exists.

The weights are hand-picked and have not been evaluated. It only ranks functions so the
rest of the pipeline can be exercised.
"""

import re
from collections.abc import Sequence

from prguard.diff.extract import ChangedFunction

_RISKY = [
    re.compile(r"[<>]=?|==|!="),  # comparisons
    re.compile(r"[+-]\s*1\b|\brange\(|\[[^\]]*:[^\]]*\]"),  # boundaries
    re.compile(r"\b(and|or|not)\b"),
    re.compile(r"\bNone\b"),
    re.compile(r"\b(try|except|raise)\b"),
    re.compile(r"def \w+\(.*=\s*(\[\]|\{\})"),  # mutable default
]


class HeuristicDetector:
    version = "heuristic-v0"
    threshold = 0.3

    def score(self, functions: Sequence[ChangedFunction]) -> list[float]:
        scores = []
        for function in functions:
            lines = function.code.split("\n")
            changed = "\n".join(lines[n - function.start_line] for n in function.changed_lines)
            hits = sum(bool(pattern.search(changed)) for pattern in _RISKY)
            scores.append(1.0 if function.has_syntax_error else min(0.35 + 0.1 * hits, 0.95))
        return scores
