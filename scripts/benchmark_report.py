"""The comparison table, from the saved predictions only.

Usage: python scripts/benchmark_report.py
"""

import json
import statistics
from pathlib import Path

import yaml

from prguard.benchmark.metrics import METRICS, by_kind, summarise

ROOT = Path(__file__).parents[1]
BASELINE = "base-all"
NAMES = {"bugs_caught": "Bugs caught", "false_positives_per_pr": "False positives / PR",
         "comment_precision": "Comment precision", "seconds_per_pr": "Seconds / PR",
         "llm_calls_per_pr": "LLM calls / PR", "tokens_per_pr": "Tokens / PR"}  # fmt: skip


def cell(entry: dict) -> str:
    if entry["value"] is None:
        return "-"
    text = f"{entry['value']:.3g}"
    if entry["ci95"]:
        text += f" [{entry['ci95'][0]:.3g}, {entry['ci95'][1]:.3g}]"
    return text


def main() -> None:
    config = yaml.safe_load((ROOT / "configs" / "benchmark.yaml").read_text(encoding="utf-8"))
    folder = ROOT / "results" / "benchmark"
    systems = {
        path.stem: [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        for path in sorted(folder.glob("*.jsonl"))
    }
    if BASELINE not in systems:
        raise SystemExit(f"run scripts/run_benchmark.py --system {BASELINE} first")
    summary = summarise(systems, BASELINE, config["bootstrap_samples"], config["seed"])
    counts = {name: by_kind(systems[name]) for name in summary}
    lines = [
        "# End-to-end comparison",
        "",
        "Written by `scripts/benchmark_report.py`. 95% intervals resample repositories.",
        "",
        "| Metric | " + " | ".join(summary) + " |",
        "|---" * (1 + len(summary)) + "|",
    ]
    for metric in METRICS:
        lines.append(
            f"| {NAMES[metric]} | " + " | ".join(cell(s[metric]) for s in summary.values()) + " |"
        )
    lines.append(
        "| Peak memory MB | " + " | ".join(str(s["peak_memory_mb"]) for s in summary.values())
        + " |"
    )  # fmt: skip
    lines += [
        "",
        "An interval of zero width comes from too few comments to resample. It is not certainty.",
        "",
        "## Counts by kind of case",
        "",
        "| System | Kind | Cases | Reached LLM | Got a comment | Bugs caught | Wrong comments |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, kinds in counts.items():
        for kind, c in kinds.items():
            caught = "-" if kind == "clean" else c["caught"]
            lines.append(
                f"| {name} | {kind} | {c['cases']} | {c['cases_reaching_llm']} | "
                f"{c['cases_with_comment']} | {caught} | {c['false_positives']} |"
            )
    note = json.loads((folder / "timing_note.json").read_text(encoding="utf-8"))
    first = [o["id"] for o in systems[BASELINE]][: note["undisturbed_first_cases"]]
    undisturbed = {
        name: statistics.mean(o["seconds"] for o in systems[name] if o["id"] in first)
        for name in summary
    }
    lines += ["", "## Timing", "", note["reason"], ""]
    for name, seconds in undisturbed.items():
        lines.append(f"- {name}, seconds / PR on the first {len(first)} cases: {seconds:.3g}")
    lines += ["", f"## Paired difference from {BASELINE}", ""]
    for name, entry in summary.items():
        for metric in METRICS:
            difference = entry[metric].get("difference")
            interval = entry[metric].get("difference_ci95")
            if difference is not None and interval:
                lines.append(
                    f"- {name}, {NAMES[metric].lower()}: {difference:+.3g} "
                    f"[{interval[0]:+.3g}, {interval[1]:+.3g}]"
                )
    (ROOT / "results" / "benchmark_table.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )
    (ROOT / "results" / "benchmark_summary.json").write_text(
        json.dumps(
            {
                name: entry
                | {"by_kind": counts[name], "undisturbed_seconds_per_pr": undisturbed[name]}
                for name, entry in summary.items()
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("\n".join(lines))


if __name__ == "__main__":
    main()
