"""Command line entry point."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from prguard.config import load_config
from prguard.detector.heuristic import HeuristicDetector
from prguard.github.summary import render
from prguard.llm.inference import LlamaCppLLM
from prguard.pipeline import review


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="prguard")
    commands = parser.add_subparsers(dest="command", required=True)
    cmd = commands.add_parser("review", help="review the changes between two commits")
    cmd.add_argument("--base", required=True)
    cmd.add_argument("--head", required=True)
    cmd.add_argument("--repo", type=Path, default=Path("."))
    cmd.add_argument("--config", type=Path)
    cmd.add_argument("--pr", type=int)
    cmd.add_argument("--output", type=Path, help="write the ReviewResult JSON here")
    cmd.add_argument("--summary", type=Path, help="append a Markdown summary here")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    result = review(
        args.repo,
        args.base,
        args.head,
        config,
        HeuristicDetector(),
        lambda: LlamaCppLLM(config),
        pr_number=args.pr,
    )
    text = result.model_dump_json(indent=2)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    if args.summary:
        with args.summary.open("a", encoding="utf-8") as handle:
            handle.write(render(result))
    sys.stdout.buffer.write((text + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
