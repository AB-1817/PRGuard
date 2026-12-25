"""Turn commit records into buggy/fixed function pairs and unrelated clean functions."""

import hashlib
import random
import re
from collections import Counter
from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel, ConfigDict

from prguard.data.code import behaviour, changed_line_numbers, dedent, parses
from prguard.data.mutate import BUG_TYPES, mutate, rewrite_without_bug
from prguard.diff.extract import changed_in_source, extract_functions
from prguard.schemas import FunctionSample


class DataConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed: int
    commitpack_revision: str
    commitpack_shards: list[int]
    excluded_licences: list[str]
    bugsinpy_revision: str
    include_message: str
    exclude_message: str
    max_functions_per_commit: int
    max_changed_lines: int
    max_function_lines: int
    min_function_lines: int
    max_synthetic: int
    max_clean: int
    noop_share: float
    near_duplicate_threshold: float
    realistic_prevalence: float
    shortcut_auc_limit: float


Record = dict[str, Any]


def repo_names(record: Record) -> list[str]:
    return [name.strip().lower() for name in record["repos"].split(",") if name.strip()]


def is_excluded_repo(record: Record, excluded: set[str]) -> bool:
    """`excluded` holds project names; matching the name alone also catches forks."""
    return any(name.split("/")[-1] in excluded for name in repo_names(record))


def is_excluded_licence(record: Record, config: DataConfig) -> bool:
    """Each entry is a prefix, so "agpl" covers every AGPL version."""
    licence = (record.get("license") or "unknown").lower()
    return licence.startswith(tuple(config.excluded_licences))


def looks_like_fix(record: Record, config: DataConfig) -> bool:
    lines = record["message"].strip().split("\n")
    subject = lines[0] if lines else ""
    return bool(
        re.search(config.include_message, subject, re.I)
        and not re.search(config.exclude_message, subject, re.I)
    )


def is_test_path(path: str) -> bool:
    return any(part.startswith("test") or part.endswith("_test.py") for part in path.split("/"))


def _size_ok(code: str, config: DataConfig) -> bool:
    return config.min_function_lines <= code.count("\n") + 1 <= config.max_function_lines


def _sample(record: Record, name: str, code: str, **fields: Any) -> FunctionSample:
    key = f"{record['commit']}:{record['new_file']}:{name}:{fields['source']}:{fields['label']}"
    return FunctionSample(
        id=hashlib.sha1(key.encode()).hexdigest()[:16],
        repo_group=repo_names(record)[0],  # merged into connected groups before splitting
        file_path=record["new_file"],
        function_name=name,
        code=code,
        licence=record["license"],
        **fields,
    )


def mined_pairs(record: Record, config: DataConfig, rejected: Counter[str]) -> list[FunctionSample]:
    old, new = record["old_contents"], record["new_contents"]
    before: dict[str, list[str]] = {}
    for original in extract_functions(old):
        before.setdefault(original.qualname, []).append(original.code)
    modified = [f for f in changed_in_source(record["new_file"], old, new) if not f.is_new]
    if not 1 <= len(modified) <= config.max_functions_per_commit:
        rejected["function count"] += 1
        return []

    samples: list[FunctionSample] = []
    for function in modified:
        candidates = before.get(function.function_name, [])
        if len(candidates) != 1:
            rejected["ambiguous function name"] += 1
            continue
        buggy, fixed = dedent(candidates[0]), dedent(function.code)
        if not (_size_ok(buggy, config) and _size_ok(fixed, config)):
            rejected["function size"] += 1
        elif not (parses(buggy) and parses(fixed)):
            rejected["does not parse as Python 3"] += 1
        elif behaviour(buggy) == behaviour(fixed):
            rejected["only comments or layout changed"] += 1
        elif len(lines := changed_line_numbers(buggy, fixed)) > config.max_changed_lines:
            rejected["change too large"] += 1
        else:
            pair = hashlib.sha1(f"{record['commit']}:{function.function_name}".encode()).hexdigest()
            common = {"source": "mined", "pair_id": pair[:16], "message": record["message"].strip()}
            samples.append(
                _sample(record, function.function_name, buggy, label=1, fixed_code=fixed,
                        bug_lines=lines, **common)
            )  # fmt: skip
            samples.append(_sample(record, function.function_name, fixed, label=0, **common))
    return samples


def candidates(record: Record, config: DataConfig) -> list[tuple[str, str]]:
    """Functions of a file that the commit did not touch.

    A record reduced by `scripts/fetch_commitpack.py` already carries them.
    """
    if "candidates" in record:
        return [(name, code) for name, code in record["candidates"] if _size_ok(code, config)]
    touched = {
        f.function_name
        for f in changed_in_source(
            record["new_file"], record["old_contents"], record["new_contents"]
        )
    }
    found = []
    for item in extract_functions(record["new_contents"]):
        code = dedent(item.code)
        if item.qualname not in touched and _size_ok(code, config) and parses(code):
            found.append((item.qualname, code))
    return found


def synthetic_and_clean(
    records: Iterable[Record], config: DataConfig, rng: random.Random
) -> list[FunctionSample]:
    """Each record gives at most one function, used for a mutant pair or as a clean sample."""
    samples: list[FunctionSample] = []
    counts: Counter[str] = Counter()
    for record in records:
        if counts["synthetic"] >= config.max_synthetic and counts["clean"] >= config.max_clean:
            break
        found = candidates(record, config)
        if not found:
            continue
        name, code = rng.choice(found)
        if counts["synthetic"] < config.max_synthetic:
            mutant, bug_type = None, None
            # Try the rarest bug type first, to keep the types as balanced as the code allows.
            for kind in sorted(BUG_TYPES, key=lambda k: (counts[k.value], rng.random())):
                mutant = mutate(code, kind, rng)
                if mutant:
                    bug_type = kind
                    break
            if mutant and bug_type and (counts["clean"] >= config.max_clean or rng.random() < 0.5):
                clean = code
                if rng.random() < config.noop_share:
                    clean = rewrite_without_bug(code, rng) or code
                pair = hashlib.sha1(f"{record['commit']}:{name}:mutant".encode()).hexdigest()[:16]
                common = {"source": "synthetic", "pair_id": pair}
                samples.append(
                    _sample(record, name, mutant, label=1, fixed_code=code, bug_type=bug_type,
                            bug_lines=changed_line_numbers(mutant, code), **common)
                )  # fmt: skip
                samples.append(_sample(record, name, clean, label=0, **common))
                counts["synthetic"] += 1
                counts[bug_type.value] += 1
                continue
        if counts["clean"] < config.max_clean:
            if rng.random() < config.noop_share:
                code = rewrite_without_bug(code, rng) or code
            samples.append(_sample(record, name, code, source="clean", label=0))
            counts["clean"] += 1
    return samples
