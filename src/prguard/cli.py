"""Command line entry point."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from prguard.config import RuntimeConfig, load_config, with_repo_settings
from prguard.detector.load import make_detector
from prguard.diff.extract import read_optional_file, resolve_commit
from prguard.github.summary import render
from prguard.llm.inference import LlamaCppLLM
from prguard.pipeline import review
from prguard.sandbox.docker import Limits
from prguard.sandbox.verify import Verifier
from prguard.schemas import ReviewResult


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
    cmd.add_argument("--detector", type=Path, help="directory with an exported detector")
    cmd.add_argument("--sandbox", action="store_true", help="test fixes in Docker")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    if args.sandbox:
        config = config.model_copy(update={"sandbox": True})
    # The base commit, not the head: a pull request must not configure its own review.
    settings = read_optional_file(args.repo, args.base, ".prguard.yml")
    problem = ""
    try:
        config = with_repo_settings(config, settings)
    except ValueError:
        problem = ".prguard.yml on the base branch is not valid and was ignored"

    result = run_review(args, config)
    if problem:
        result.errors.append(problem)
    text = result.model_dump_json(indent=2)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    if args.summary:
        with args.summary.open("a", encoding="utf-8") as handle:
            handle.write(render(result))
    sys.stdout.buffer.write((text + "\n").encode("utf-8"))
    return 0


def run_review(args: argparse.Namespace, config: RuntimeConfig) -> ReviewResult:
    detector = make_detector(config, args.detector)

    def run(checker: Verifier | None) -> ReviewResult:
        return review(
            args.repo,
            args.base,
            args.head,
            config,
            detector,
            lambda: LlamaCppLLM(config),
            pr_number=args.pr,
            checker=checker,
        )

    if not config.sandbox:
        return run(None)
    head_sha = resolve_commit(args.repo, args.head)
    with Verifier(args.repo, head_sha, Limits(seconds=config.test_timeout_seconds)) as verifier:
        return run(verifier)


if __name__ == "__main__":
    raise SystemExit(main())
