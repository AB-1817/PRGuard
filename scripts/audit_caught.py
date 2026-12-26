"""Run the cases a system "caught" again and save what it said, so a person can judge the comments.

Usage: python scripts/audit_caught.py
Writes runs/caught_audit_base-all.jsonl, which holds code from the cases: do not commit it.
Covers base-all, the system with enough caught cases to judge.
"""

import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from run_benchmark import ROOT, Everything, make_case_repo

from prguard.config import RuntimeConfig
from prguard.llm.inference import LlamaCppLLM
from prguard.llm.prompts import fixed_marker
from prguard.pipeline import review

SYSTEM = "base-all"


def main() -> None:
    saved = ROOT / "results" / "benchmark" / f"{SYSTEM}.jsonl"
    rows = [json.loads(x) for x in saved.read_text(encoding="utf-8").splitlines()]
    caught = {row["id"]: row for row in rows if row["caught"]}
    cases_path = ROOT / "data" / "benchmark" / "cases.jsonl"
    cases = [json.loads(x) for x in cases_path.read_text(encoding="utf-8").splitlines()]
    config = RuntimeConfig().model_copy(update={"max_functions": 100})
    llm = LlamaCppLLM(config)
    with (ROOT / "results" / "test_access.log").open("a", encoding="utf-8", newline="\n") as log:
        log.write(f"{datetime.now(UTC).isoformat(timespec='seconds')} audit of caught, {SYSTEM}\n")
    out = ROOT / "runs" / f"caught_audit_{SYSTEM}.jsonl"
    with out.open("w", encoding="utf-8", newline="\n") as handle:
        for case in cases:
            if case["id"] not in caught:
                continue
            with tempfile.TemporaryDirectory() as directory:
                base, head = make_case_repo(case, Path(directory))
                key = case["id"]
                result = review(
                    Path(directory),
                    base,
                    head,
                    config,
                    Everything(),
                    lambda: llm,
                    marker_for=lambda code, key=key: fixed_marker(f"{key}:{code}"),
                ).model_dump(mode="json")
            same = len(result["findings"]) == caught[key]["comments"]
            row = {"id": key, "same_as_saved": same, "bug": case["bug"], "files": case["files"],
                   "findings": result["findings"]}  # fmt: skip
            handle.write(json.dumps(row) + "\n")
            handle.flush()
            print(key, "same number of comments:", same, flush=True)


if __name__ == "__main__":
    main()
