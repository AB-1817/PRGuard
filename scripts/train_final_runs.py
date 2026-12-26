"""Train the three final detector runs one after another on a single GPU (Colab).

A Colab session loses its files when it ends, so each finished run is stored as one zip in a
folder that survives, such as Google Drive. Start again after a disconnect: runs whose zip is
there are skipped. At most the run in progress is lost.

Usage: python scripts/train_final_runs.py --data DIR --save DIR [--out DIR]
"""

import argparse
import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]

# Chosen on validation data by the first session (scripts/run_experiments.py).
CHOSEN = {
    "final_run": "bce-both-window",
    "seed_runs": ["bce-both-window", "final-seed14", "final-seed15"],
    "loss": "bce",
    "sources": "[mined, synthetic, clean]",
    "truncation": "window",
}
SEEDS = {"bce-both-window": 13, "final-seed14": 14, "final-seed15": 15}


def command(name: str, data: Path, out: Path) -> list[str]:
    parts = [sys.executable, str(ROOT / "scripts" / "train_detector.py"), "--name", name]
    parts += ["--seed", str(SEEDS[name]), "--data", str(data), "--out", str(out), "--resume"]
    for key in ("loss", "sources", "truncation"):
        parts += ["--set", f"{key}={CHOSEN[key]}"]
    return parts


def train(parts: list[str], log: Path, note_every: float = 300) -> bool:
    """Run one training, with a sign of life every few minutes. True if it succeeded."""
    began = time.time()
    with log.open("a", encoding="utf-8") as handle:
        process = subprocess.Popen(parts, stdout=handle, stderr=subprocess.STDOUT)
        while True:
            try:
                process.wait(timeout=note_every)
                break
            except subprocess.TimeoutExpired:
                print(f"  still training, {(time.time() - began) / 60:.0f} min", flush=True)
    return process.returncode == 0


def pack(name: str, out: Path, target: Path) -> None:
    """Store everything but the resume file. The zip gets its final name only when complete."""
    part = target.with_suffix(".part")
    files = [p for p in sorted((out / name).iterdir()) if p.name != "last.pt"]
    with zipfile.ZipFile(part, "w") as archive:
        for file in (out / "chosen.json", out / f"{name}.log", *files):
            archive.write(file, f"runs/{file.relative_to(out).as_posix()}")
    part.replace(target)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--save", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    args.save.mkdir(parents=True, exist_ok=True)
    (args.out / "chosen.json").write_text(json.dumps(CHOSEN, indent=2) + "\n", encoding="utf-8")

    for name in SEEDS:
        target = args.save / f"{name}.zip"
        if zipfile.is_zipfile(target):
            print(f"{name}: already saved", flush=True)
            continue
        print(f"{name}: training", flush=True)
        log = args.out / f"{name}.log"
        parts = command(name, args.data, args.out)
        if not train(parts, log) and not train(parts, log):  # once more, from its checkpoint
            raise SystemExit(f"{name}: FAILED\n{log.read_text(encoding='utf-8')[-3000:]}")
        pack(name, args.out, target)
        (args.out / name / "last.pt").unlink(missing_ok=True)
        print(f"{name}: saved", flush=True)
    print(f"READY: all {len(SEEDS)} runs are saved")


if __name__ == "__main__":
    main()
