"""Everything that follows the fine-tuning notebook, in one command. Safe to start again.

Unpacks the notebook's results, then measures the fine-tuned model: comparison table, hidden
instructions, and the two benchmark systems that use it. Several hours on a laptop CPU.

Usage:
  uv run --no-sync python scripts/after_finetuning.py --model model-q4_k_m.gguf \
    --results llm_results.zip
"""

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
DETECTOR = ROOT / "runs" / "bce-both-window" / "export"
FOLDERS = ("results/llm/ft-q4", "runs/llm-eval/ft-q4", "runs/llm/final/")


def unpack(archive_path: Path, root: Path) -> list[str]:
    """Extract only the files the notebook is meant to send back."""
    with zipfile.ZipFile(archive_path) as archive:
        wanted = [n for n in archive.namelist() if n.startswith(FOLDERS) and ".." not in n]
        archive.extractall(root, wanted)
    return wanted


def steps(model: Path) -> list[tuple[Path | None, list[str]]]:
    """(result file that shows the step is done, command). `None`: always run."""
    benchmark = ["run_benchmark.py", "--model", str(model), "--system"]
    return [
        (ROOT / "results/llm/ft-q4_val.json", ["eval_llm.py", "--name", "ft-q4", "--split", "val",
                                               "--model", str(model)]),
        (None, ["llm_table.py", "--split", "val"]),
        (None, [*benchmark, "det-ft", "--detector", str(DETECTOR)]),
        (None, [*benchmark, "ft-all"]),
        (None, ["benchmark_report.py"]),
        (ROOT / "results/injection_eval_ft-q4.json",
         ["injection_eval.py", "--name", "ft-q4", "--model", str(model)]),
        (ROOT / "data/processed/rating_sheet.csv",
         ["make_rating_sheet.py", "--runs", "base-zero_val", "ft-q4_val"]),
    ]  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    if not args.model.is_file():
        raise SystemExit(f"no such file: {args.model}")
    for name in unpack(args.results, ROOT):
        print("unpacked", name)
    summary = json.loads((ROOT / "runs/llm/final/summary.json").read_text(encoding="utf-8"))
    summary.pop("log", None)
    (ROOT / "results" / "llm_training.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    for done, (script, *rest) in steps(args.model.resolve()):
        if done is not None and done.exists():
            print(f"{script}: already done", flush=True)
            continue
        print(f"{script} {' '.join(rest)}", flush=True)
        subprocess.run([sys.executable, str(ROOT / "scripts" / script), *rest], check=True)
    print("DONE. Tables: results/llm_comparison_val.md and results/benchmark_table.md")


if __name__ == "__main__":
    main()
