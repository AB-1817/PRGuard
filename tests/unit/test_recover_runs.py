import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "scripts"))

from recover_detector_runs import printed_runs  # noqa: E402


def test_each_run_gets_its_own_printed_metrics() -> None:
    first, second = {"seed": 13, "metrics": {"mined": {"n": 1}}}, {"seed": 14}
    chosen = {"seed_runs": ["b"]}
    parts = ["a: training", "Loading {weights}", json.dumps(first, indent=2)]
    parts += ["a: already finished", "b: training", json.dumps(second, indent=2)]
    text = "\n".join([*parts, json.dumps(chosen, indent=2), ""])
    assert printed_runs(text) == ({"a": first, "b": second}, chosen)
