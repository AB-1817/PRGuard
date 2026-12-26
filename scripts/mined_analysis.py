"""Why is the detector at chance on real bugs? Look at what the mined fixes are.

An AI reader (not a human audit) sorted 40 random training pairs by whether the bug can be seen in
the function alone. The rule in `prguard.data.fix_kind` is compared with that reading, then
applied to all mined pairs. Test data is not read.

Usage: python scripts/mined_analysis.py
Writes results/mined_analysis.json.
"""

import json
import random
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

from prguard.data.fix_kind import fix_kind

ROOT = Path(__file__).parents[1]
SEED = 2026
# Position in the seeded sample -> reading. Everything else needs knowledge of the project, an
# outside service or the intended behaviour.
VISIBLE = {8, 17, 25, 26, 30, 36, 37}
LIBRARY = {5, 9, 12, 18, 19}  # visible to someone who knows the library or Python 3
NOT_A_BUG = {6, 14, 20, 22, 28, 40}


def reading(position: int) -> str:
    for name, group in (("visible", VISIBLE), ("library", LIBRARY), ("not_a_bug", NOT_A_BUG)):
        if position in group:
            return name
    return "needs_outside_knowledge"


def main() -> None:
    output: dict = {"read_by": "AI reader, one pass, not a human audit"}
    for split in ("train", "val"):
        rows = pq.read_table(ROOT / "data" / "processed" / f"{split}.parquet").to_pylist()
        buggy = [r for r in rows if r["source"] == "mined" and r["label"] == 1]
        kinds = Counter(fix_kind(r["code"], r["fixed_code"]) for r in buggy)
        output[split] = {"pairs": len(buggy), "rule": dict(kinds)}
        if split == "train":
            random.Random(SEED).shuffle(buggy)
            sample = list(enumerate(buggy[:40], 1))
            output["reading"] = dict(Counter(reading(n) for n, _ in sample))
            cross: dict[str, Counter[str]] = {}
            for n, r in sample:
                kind = fix_kind(r["code"], r["fixed_code"])
                cross.setdefault(kind, Counter())[reading(n)] += 1
            output["rule_against_reading"] = {k: dict(v) for k, v in cross.items()}
    path = ROOT / "results" / "mined_analysis.json"
    path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
