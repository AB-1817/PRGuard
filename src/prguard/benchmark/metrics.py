"""Compare systems on the same cases, with confidence intervals by repository."""

import random
import statistics
from collections.abc import Callable, Sequence
from typing import Any

Outcome = dict[str, Any]  # one system on one case


def outcome(case: dict[str, Any], result: dict[str, Any], tolerance: int) -> Outcome:
    """`result` is a ReviewResult as a dict."""
    bug, caught, false_positives = case["bug"], False, 0
    for item in result["findings"]:
        line = item["finding"]["line"]
        if (
            bug
            and item["file_path"] == bug["file"]
            and line is not None
            and any(abs(line - true) <= tolerance for true in bug["lines"])
        ):
            caught = True
        else:
            false_positives += 1
    metrics = result["metrics"]
    return {
        "id": case["id"],
        "kind": case["kind"],
        "repo_group": case["repo_group"],
        "has_bug": bug is not None,
        "caught": caught,
        "false_positives": false_positives,
        "comments": len(result["findings"]),
        "statuses": [item["verification_status"] for item in result["findings"]],
        "seconds": result["runtime_seconds"],
        "llm_calls": metrics["llm_calls"],
        "tokens": metrics["prompt_tokens"] + metrics["completion_tokens"],
        "peak_memory_mb": metrics["peak_memory_mb"],
    }


def _ratio(top: Sequence[float], bottom: Sequence[float]) -> float | None:
    return sum(top) / sum(bottom) if sum(bottom) else None


METRICS: dict[str, Callable[[list[Outcome]], float | None]] = {
    "bugs_caught": lambda o: _ratio(
        [x["caught"] for x in o if x["has_bug"]], [x["has_bug"] for x in o]
    ),
    "false_positives_per_pr": lambda o: _ratio([x["false_positives"] for x in o], [1] * len(o)),
    "comment_precision": lambda o: _ratio([x["caught"] for x in o], [x["comments"] for x in o]),
    "seconds_per_pr": lambda o: _ratio([x["seconds"] for x in o], [1] * len(o)),
    "llm_calls_per_pr": lambda o: _ratio([x["llm_calls"] for x in o], [1] * len(o)),
    "tokens_per_pr": lambda o: _ratio([x["tokens"] for x in o], [1] * len(o)),
}


def _resamples(cases: list[Outcome], samples: int, seed: int) -> list[list[int]]:
    """Indices into `cases`, drawing whole repositories with replacement."""
    groups: dict[str, list[int]] = {}
    for index, case in enumerate(cases):
        groups.setdefault(case["repo_group"], []).append(index)
    names = sorted(groups)
    rng = random.Random(seed)
    return [
        [i for name in rng.choices(names, k=len(names)) for i in groups[name]]
        for _ in range(samples)
    ]


def _interval(values: list[float]) -> list[float] | None:
    if len(values) < 2:
        return None
    cuts = statistics.quantiles(values, n=40, method="inclusive")  # 2.5% steps
    return [cuts[0], cuts[-1]]


def summarise(
    systems: dict[str, list[Outcome]], baseline: str, samples: int, seed: int
) -> dict[str, Any]:
    """Every system must cover the same cases. Differences are paired, case by case."""
    order = [o["id"] for o in systems[baseline]]
    for name, outcomes in systems.items():
        if sorted(o["id"] for o in outcomes) != sorted(order):
            raise ValueError(f"{name} was not run on the same cases as {baseline}")
    aligned = {
        name: sorted(outcomes, key=lambda o: order.index(o["id"]))
        for name, outcomes in systems.items()
    }
    draws = _resamples(aligned[baseline], samples, seed)
    result: dict[str, Any] = {}
    for name, outcomes in aligned.items():
        entry: dict[str, Any] = {}
        for metric, compute in METRICS.items():
            value = compute(outcomes)
            drawn = [compute([outcomes[i] for i in draw]) for draw in draws]
            entry[metric] = {
                "value": value,
                "ci95": _interval([v for v in drawn if v is not None]),
            }
            if name != baseline:
                other = aligned[baseline]
                differences = []
                for draw, mine in zip(draws, drawn, strict=True):
                    theirs = compute([other[i] for i in draw])
                    if mine is not None and theirs is not None:
                        differences.append(mine - theirs)
                base_value = compute(other)
                entry[metric]["difference"] = (
                    None if value is None or base_value is None else value - base_value
                )
                entry[metric]["difference_ci95"] = _interval(differences)
        entry["peak_memory_mb"] = max(o["peak_memory_mb"] for o in outcomes)
        statuses = [s for o in outcomes for s in o["statuses"]]
        entry["verification"] = {s: statuses.count(s) for s in sorted(set(statuses))}
        entry["cases"] = len(outcomes)
        result[name] = entry
    return result


def by_kind(outcomes: list[Outcome]) -> dict[str, dict[str, int]]:
    """Plain counts for real, injected and clean cases, which must never be merged silently."""
    result: dict[str, dict[str, int]] = {}
    for kind in ("real", "synthetic", "clean"):
        cases = [o for o in outcomes if o["kind"] == kind]
        result[kind] = {
            "cases": len(cases),
            "caught": sum(o["caught"] for o in cases),
            "false_positives": sum(o["false_positives"] for o in cases),
            "cases_with_comment": sum(o["comments"] > 0 for o in cases),
            "cases_reaching_llm": sum(o["llm_calls"] > 0 for o in cases),
        }
    return result
