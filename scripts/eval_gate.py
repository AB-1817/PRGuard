"""Fail if the detector does clearly worse on the fixed set than the recorded value.

Usage: python scripts/eval_gate.py [--detector DIR] [--record]
"""

import argparse
import json
import sys
from pathlib import Path

from prguard.config import RuntimeConfig, load_config
from prguard.detector.load import make_detector
from prguard.diff.extract import changed_in_source

ROOT = Path(__file__).parents[1]
BASELINE = ROOT / "configs" / "eval_gate.json"
sys.path.insert(0, str(ROOT / "tests" / "eval"))

from cases import PAIRS  # noqa: E402


def pair_accuracy(config: RuntimeConfig, directory: Path | None) -> tuple[str, float]:
    """How often the buggy version scores above its fix; a tie counts as half."""
    detector = make_detector(config, directory)
    total = 0.0
    for buggy, fixed in PAIRS:
        # As a PR would show it: each version arriving as a change to the other.
        [introduced] = changed_in_source("m.py", fixed, buggy)
        [repaired] = changed_in_source("m.py", buggy, fixed)
        high, low = detector.score([introduced, repaired])
        total += 1.0 if high > low else 0.5 if high == low else 0.0
    return detector.version, total / len(PAIRS)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detector", type=Path)
    parser.add_argument("--record", action="store_true", help="write the current value")
    args = parser.parse_args()
    version, value = pair_accuracy(load_config(ROOT / "configs" / "runtime.yaml"), args.detector)
    if args.record:
        content = {"detector": version, "pair_accuracy": value, "tolerance": 0.1}
        BASELINE.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(content)
        return 0
    expected = json.loads(BASELINE.read_text(encoding="utf-8"))
    if version != expected["detector"]:
        print(f"the baseline is for {expected['detector']}, not {version}: record it again")
        return 1
    floor = expected["pair_accuracy"] - expected["tolerance"]
    print(f"{version}: pair accuracy {value:.2f} (recorded {expected['pair_accuracy']:.2f})")
    return 0 if value >= floor else 1


if __name__ == "__main__":
    raise SystemExit(main())
