"""Build the Phase 2 dataset, its report, the dataset card and the audit sheet.

Usage: uv run --extra data python scripts/build_dataset.py
"""

import argparse
import csv
import json
import random
import sys
import urllib.request
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import yaml
from fetch_commitpack import shard_path

from prguard.data.dedup import deduplicate, unit_of
from prguard.data.mine import (
    DataConfig,
    Record,
    is_excluded_licence,
    is_excluded_repo,
    looks_like_fix,
    mined_pairs,
    repo_names,
    synthetic_and_clean,
)
from prguard.data.shortcut import shortcut_auc
from prguard.data.split import SPLITS, Groups, split_of

ROOT = Path(__file__).parents[1]
BUGSINPY = "https://api.github.com/repos/soarsmu/BugsInPy"


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "dataset-builder"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return bytes(response.read())


def bugsinpy_projects(revision: str, cache: Path) -> tuple[str, set[str]]:
    """Names of the BugsInPy projects and their repositories. Pins the commit used."""
    if cache.exists():
        saved = json.loads(cache.read_text())
        return saved["commit"], set(saved["names"])
    commit = json.loads(fetch(f"{BUGSINPY}/commits/{revision}"))["sha"]
    names: set[str] = set()
    for entry in json.loads(fetch(f"{BUGSINPY}/contents/projects?ref={commit}")):
        if entry["type"] != "dir":
            continue
        raw = "https://raw.githubusercontent.com/soarsmu/BugsInPy"
        info = fetch(f"{raw}/{commit}/projects/{entry['name']}/project.info").decode()
        names.add(entry["name"].lower())
        for line in info.splitlines():
            if line.startswith("github_url"):
                url = line.split("=", 1)[1].strip().strip('"').rstrip("/")
                names.add(url.split("/")[-1].removesuffix(".git").lower())
    cache.write_text(json.dumps({"commit": commit, "names": sorted(names)}))
    return commit, names


def read_records(sources: list[Path], limit: int | None) -> Iterator[Record]:
    rows = 0
    for source in sources:
        with source.open(encoding="utf-8") as handle:
            for line in handle:
                if limit and rows >= limit:
                    return
                rows += 1
                yield json.loads(line)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "data.yaml")
    parser.add_argument("--limit", type=int, help="use only the first N rows (smoke test)")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "processed")
    args = parser.parse_args()
    config = DataConfig.model_validate(yaml.safe_load(args.config.read_text()))
    rng = random.Random(config.seed)

    raw = ROOT / "data" / "raw"
    sources = [shard_path(config, shard) for shard in config.commitpack_shards]
    if missing := [path.name for path in sources if not path.exists()]:
        sys.exit(f"Run scripts/fetch_commitpack.py first. Missing: {missing}")
    bugsinpy_commit, excluded = bugsinpy_projects(config.bugsinpy_revision, raw / "bugsinpy.json")

    groups = Groups()
    others: list[Record] = []
    mined = []
    rejected: Counter[str] = Counter()
    rows = fix_commits = 0
    for record in read_records(sources, args.limit):
        rows += 1
        if not repo_names(record):
            rejected["no repository"] += 1
            continue
        groups.join(repo_names(record))  # before filtering, so every link counts
        if "skipped" in record:
            rejected[record["skipped"]] += 1
        elif is_excluded_licence(record, config):
            rejected["excluded licence"] += 1
        elif is_excluded_repo(record, excluded):
            rejected["BugsInPy project or fork"] += 1
        elif "candidates" in record:
            others.append(record)
        elif looks_like_fix(record, config):
            fix_commits += 1
            mined.extend(mined_pairs(record, config, rejected))  # not kept, to save memory

    rng.shuffle(others)
    generated = synthetic_and_clean(others, config, rng)

    # Mined first, so a duplicate between sources keeps the real bug.
    samples = deduplicate(mined + generated, config.near_duplicate_threshold)
    for sample in samples:
        sample.repo_group = groups.find(sample.repo_group)

    split = {s.id: split_of(s.repo_group, config.seed) for s in samples}
    # "Realistic" subsets: all clean functions plus just enough bugs to reach the prevalence.
    realistic: set[str] = set()
    for name in ("val", "test"):
        members = [s for s in samples if split[s.id] == name]
        negatives = [s for s in members if s.source == "clean"]
        positives = [s for s in members if s.label == 1]
        share = config.realistic_prevalence
        wanted = min(len(positives), round(len(negatives) * share / (1 - share)))
        realistic.update(s.id for s in negatives + rng.sample(positives, wanted))

    args.out.mkdir(parents=True, exist_ok=True)
    for name in SPLITS:
        table = [
            {**s.model_dump(mode="json"), "realistic": s.id in realistic}
            for s in samples
            if split[s.id] == name
        ]
        pq.write_table(pa.Table.from_pylist(table), args.out / f"{name}.parquet")

    train = [s for s in samples if split[s.id] == "train"]
    auc = {
        source_name: round(shortcut_auc([s for s in train if s.source == source_name]), 4)
        for source_name in ("mined", "synthetic")
    }
    counts = {
        name: {
            "total": sum(split[s.id] == name for s in samples),
            "by_source": Counter(s.source for s in samples if split[s.id] == name),
            "by_label": Counter(str(s.label) for s in samples if split[s.id] == name),
            "synthetic_bug_types": Counter(
                str(s.bug_type) for s in samples if split[s.id] == name and s.bug_type
            ),
            "realistic_total": sum(split[s.id] == name and s.id in realistic for s in samples),
            "realistic_buggy": sum(
                s.label for s in samples if split[s.id] == name and s.id in realistic
            ),
        }
        for name in SPLITS
    }
    group_sizes = Counter(s.repo_group for s in samples)
    report = {
        "config": config.model_dump(),
        "bugsinpy_commit": bugsinpy_commit,
        "rows_read": rows,
        "fix_commits_by_message": fix_commits,
        "rejected": dict(rejected),
        "mined_samples_before_dedup": len(mined),
        "samples_before_dedup": len(mined) + len(generated),
        "samples_after_dedup": len(samples),
        "repo_groups": len(group_sizes),
        "largest_group_share": round(max(group_sizes.values()) / len(samples), 4),
        "splits": counts,
        "shortcut_auc_train": auc,
    }
    results = ROOT / "results" if not args.limit else args.out
    (results / "dataset_report.json").write_text(json.dumps(report, indent=2) + "\n")
    if not args.limit:
        write_card(report, ROOT / "docs" / "DATASET_CARD.md")

    mined_train = [s for s in train if s.source == "mined" and s.label == 1]
    audit = rng.sample(mined_train, min(100, len(mined_train)))
    audit_path = args.out / "audit_100.csv"
    if audit_path.exists():
        print(f"Kept existing {audit_path}, so that no judgements are overwritten.")
    else:
        with audit_path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["pair", "message", "before", "after", "is_real_bug_fix(y/n)", "note"])
            for sample in audit:
                cells = [sample.message, sample.code, sample.fixed_code or ""]
                # A leading quote stops spreadsheets from running a cell as a formula.
                safe = ["'" + c if c.startswith(("=", "+", "-", "@")) else c for c in cells]
                writer.writerow([unit_of(sample), *safe, "", ""])

    print(json.dumps(report, indent=2))
    bad = {name: value for name, value in auc.items() if value > config.shortcut_auc_limit}
    if bad:
        sys.exit(f"Shortcut check failed: {bad}")


def audit_lines() -> list[str]:
    path = ROOT / "results" / "label_audit.json"
    if not path.exists():
        return ["Not yet audited."]
    audit = json.loads(path.read_text(encoding="utf-8"))
    owner, screen = audit["owner_audit"], audit["ai_screen"]
    return [
        f"{audit['size']} random mined training pairs (`results/label_audit.json`):",
        "",
        f"- Owner's audit: {owner['not_a_fix']} were not real bug fixes.",
        f"- Separate AI screen of the same pairs: {screen['not_a_fix']} were not, and "
        f"{screen['unsure']} were unclear.",
    ]


def write_card(report: dict, path: Path) -> None:
    config = report["config"]
    lines = [
        "# Dataset card",
        "",
        "Generated by `scripts/build_dataset.py` from `results/dataset_report.json`. Do not edit.",
        "",
        "## Sources",
        f"- CommitPack Python shards {config['commitpack_shards']}, revision "
        f"`{config['commitpack_revision']}` (MIT card; each sample keeps its repository licence).",
        f"- BugsInPy commit `{report['bugsinpy_commit']}` supplies only the list of projects to "
        "exclude. None of its bugs are in these splits.",
        "",
        f"- Licences left out: {', '.join(config['excluded_licences'])}.",
        "",
        "## Construction",
        "- `mined`: a function before (label 1) and after (label 0) a commit whose subject "
        "looks like a fix. The labels are heuristic.",
        "- `synthetic`: an injected bug (1) and its original (0). The original is assumed correct.",
        "- `clean`: a function the commit did not touch. Assumed, not proven, bug-free.",
        f"- Near duplicates removed at MinHash similarity {config['near_duplicate_threshold']}.",
        "- Split 80/10/10 by connected repository group.",
        f"- `realistic` subsets of val and test use {config['realistic_prevalence']:.0%} bug "
        "prevalence, which is an assumption.",
        "",
        "## Label audit",
        "",
        "Done before the licence filter was added, on pairs mined the same way.",
        "",
        *audit_lines(),
        "",
        "## Known limitation",
        "",
        "These functions are shorter than the BugsInPy ones (`results/length_gap.json`), and "
        f"functions over {config['max_function_lines']} lines are left out.",
        "",
        "## Counts",
        "",
        f"Rows read: {report['rows_read']}. Fix-like commits: {report['fix_commits_by_message']}. "
        f"Samples before and after deduplication: {report['samples_before_dedup']} and "
        f"{report['samples_after_dedup']}.",
        "",
        "| Split | Total | Mined | Synthetic | Clean | Buggy | Realistic (buggy) |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, c in report["splits"].items():
        by = c["by_source"]
        realistic = f"{c['realistic_total']} ({c['realistic_buggy']})" if name != "train" else "-"
        lines.append(
            f"| {name} | {c['total']} | {by.get('mined', 0)} | {by.get('synthetic', 0)} | "
            f"{by.get('clean', 0)} | {c['by_label'].get('1', 0)} | {realistic} |"
        )
    lines += [
        "",
        "## Synthetic bug types",
        "",
        "| Type | Train | Val | Test |",
        "|---|---|---|---|",
    ]
    types = sorted({t for c in report["splits"].values() for t in c["synthetic_bug_types"]})
    for kind in types:
        cells = [str(c["synthetic_bug_types"].get(kind, 0)) for c in report["splits"].values()]
        lines.append(f"| {kind} | {' | '.join(cells)} |")
    lines += [
        "",
        "## Shortcut check",
        "",
        "ROC-AUC of a classifier using only length, token count and comment count, train split, "
        f"grouped cross-validation (limit {config['shortcut_auc_limit']}): "
        + ", ".join(f"{k} {v}" for k, v in report["shortcut_auc_train"].items()),
        "",
        "## Rejected",
        "",
        *[f"- {reason}: {count}" for reason, count in sorted(report["rejected"].items())],
        "",
        "Rejection counts mix units: rows for repository and path filters, functions or commits "
        "for the mining filters.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
