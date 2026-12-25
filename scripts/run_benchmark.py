"""Run one system on the frozen cases. Resumable.

The four systems of the specification:
  base-all   stock model on every changed function     (no --detector, no --model)
  ft-all     fine-tuned model on every changed function (--model)
  det-base   detector, then stock model on the top 3    (--detector)
  det-ft     detector, then fine-tuned model on the top 3

Usage: python scripts/run_benchmark.py --system det-ft --model M.gguf --detector DIR
Predictions (no source code) go to results/benchmark/<system>.jsonl.
"""

import argparse
import json
import subprocess
import tempfile
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from prguard.benchmark.metrics import outcome
from prguard.config import RuntimeConfig
from prguard.detector.load import make_detector
from prguard.diff.extract import ChangedFunction
from prguard.llm.inference import LlamaCppLLM
from prguard.llm.prompts import fixed_marker
from prguard.pipeline import review

ROOT = Path(__file__).parents[1]
SYSTEMS = {"base-all": (False, False), "ft-all": (False, True),
           "det-base": (True, False), "det-ft": (True, True)}  # fmt: skip


class Everything:
    """No selection: every changed function goes to the model."""

    version = "none"
    threshold = 0.0

    def score(self, functions: Sequence[ChangedFunction]) -> list[float]:
        return [1.0] * len(functions)


def make_case_repo(case: dict[str, Any], directory: Path) -> tuple[str, str]:
    def git(*args: str) -> str:
        identity = ["-c", "user.name=bench", "-c", "user.email=bench@example.invalid",
                    "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false"]  # fmt: skip
        command = ["git", "-C", str(directory), *identity, *args]
        return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-q")
    shas = []
    for version in ("base", "head"):
        for file in case["files"]:
            path = directory / file["path"]
            path.write_text(file[version] + "\n", encoding="utf-8", newline="\n")
        git("add", "-A")
        git("commit", "-q", "-m", version)
        shas.append(git("rev-parse", "HEAD"))
    return shas[0], shas[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", choices=SYSTEMS, required=True)
    parser.add_argument("--model", help="fine-tuned GGUF file")
    parser.add_argument("--detector", type=Path, help="exported detector directory")
    parser.add_argument("--limit", type=int, help="first N cases only (smoke test)")
    args = parser.parse_args()
    use_detector, use_fine_tuned = SYSTEMS[args.system]
    if use_detector != bool(args.detector) or use_fine_tuned != bool(args.model):
        parser.error(f"{args.system} needs --detector: {use_detector}, --model: {use_fine_tuned}")

    settings = yaml.safe_load((ROOT / "configs" / "benchmark.yaml").read_text(encoding="utf-8"))
    cases_path = ROOT / "data" / "benchmark" / "cases.jsonl"
    cases = [json.loads(x) for x in cases_path.read_text(encoding="utf-8").splitlines()]
    cases = cases[: args.limit] if args.limit else cases

    config = RuntimeConfig(llm_path=args.model)
    if not use_detector:
        config = config.model_copy(update={"max_functions": 100})
    detector = make_detector(config, args.detector) if use_detector else Everything()
    llm = LlamaCppLLM(config)

    folder = ROOT / ("runs" if args.limit else "results") / "benchmark"
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{args.system}.jsonl"
    done = set()
    if out.exists():
        done = {json.loads(x)["id"] for x in out.read_text(encoding="utf-8").splitlines()}
    if not args.limit and not done:
        with (ROOT / "results" / "test_access.log").open("a", encoding="utf-8") as log:
            now = datetime.now(UTC).isoformat(timespec="seconds")
            log.write(f"{now} benchmark run {args.system}\n")

    with out.open("a", encoding="utf-8", newline="\n") as handle:
        for number, case in enumerate(cases, 1):
            if case["id"] in done:
                continue
            with tempfile.TemporaryDirectory() as directory:
                base, head = make_case_repo(case, Path(directory))
                key = case["id"]
                result = review(
                    Path(directory),
                    base,
                    head,
                    config,
                    detector,
                    lambda: llm,
                    marker_for=lambda code, key=key: fixed_marker(f"{key}:{code}"),
                ).model_dump(mode="json")
            row = outcome(case, result, settings["line_tolerance"])
            row["model_versions"] = result["model_versions"]
            handle.write(json.dumps(row) + "\n")
            handle.flush()
            print(f"{number}/{len(cases)} {case['id']} caught={row['caught']}", flush=True)


if __name__ == "__main__":
    main()
