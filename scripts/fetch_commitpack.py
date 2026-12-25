"""Stream CommitPack Python shards and keep only what the dataset build needs.

Usage: uv run --extra data python scripts/fetch_commitpack.py

A shard is about 524 MB and is never stored whole. Each input row becomes one small output row:
its repository names (needed to group repositories), plus either the whole record (fix-like
commits) or a few untouched functions (other commits). A finished shard is not fetched again.
"""

import json
import random
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import yaml

from prguard.data.mine import DataConfig, Record, candidates, looks_like_fix
from prguard.diff.extract import is_test_path

ROOT = Path(__file__).parents[1]
URL = (
    "https://huggingface.co/datasets/bigcode/commitpack/resolve/{}/data/python/python-{:04d}.jsonl"
)
KEPT = ("commit", "new_file", "repos", "license", "message")
FUNCTIONS_PER_FILE = 5


def shard_path(config: DataConfig, shard: int) -> Path:
    name = f"commitpack-{config.commitpack_revision[:12]}-{shard:04d}.jsonl"
    return ROOT / "data" / "raw" / name


def stream_lines(url: str, attempts: int = 20) -> Iterator[bytes]:
    """Yield the lines of a remote file, reconnecting from the last byte received."""
    received, total, buffer, failures = 0, None, b"", 0
    while total is None or received < total:
        headers = {"User-Agent": "dataset-builder", "Range": f"bytes={received}-"}
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=120) as response:
                if response.status != 206:
                    raise OSError(f"server ignored the range request ({response.status})")
                total = int(response.headers["Content-Range"].rsplit("/", 1)[1])
                while chunk := response.read(1 << 20):
                    received += len(chunk)
                    failures = 0
                    *lines, buffer = (buffer + chunk).split(b"\n")
                    yield from lines
        except OSError as error:
            failures += 1
            if failures > attempts:
                raise
            print(f"  connection problem at byte {received}: {error}; retrying", flush=True)
            time.sleep(min(60, 5 * failures))
    if buffer:
        yield buffer


def reduce(record: Record, config: DataConfig) -> Record:
    slim: Record = {"repos": record["repos"]}
    path = record["new_file"]
    if not path.endswith(".py") or is_test_path(path):
        return slim | {"skipped": "test or non-.py file"}
    slim |= {key: record[key] for key in KEPT}
    if looks_like_fix(record, config):
        return slim | {key: record[key] for key in ("old_contents", "new_contents")}
    found = candidates(record, config)
    chosen = random.Random(record["commit"]).sample(found, min(FUNCTIONS_PER_FILE, len(found)))
    return slim | {"candidates": chosen}


def main() -> None:
    config = DataConfig.model_validate(yaml.safe_load((ROOT / "configs/data.yaml").read_text()))
    (ROOT / "data" / "raw").mkdir(parents=True, exist_ok=True)
    for shard in config.commitpack_shards:
        target = shard_path(config, shard)
        if target.exists():
            print(f"shard {shard}: already fetched")
            continue
        partial = target.with_suffix(".partial")
        rows = 0
        with partial.open("w", encoding="utf-8") as output:
            for line in stream_lines(URL.format(config.commitpack_revision, shard)):
                if not line.strip():
                    continue
                output.write(json.dumps(reduce(json.loads(line), config)) + "\n")
                rows += 1
                if rows % 2000 == 0:
                    print(f"shard {shard}: {rows} rows", flush=True)
        partial.replace(target)
        size = target.stat().st_size / 1e6
        print(f"shard {shard}: done, {rows} rows, kept {size:.0f} MB", flush=True)


if __name__ == "__main__":
    main()
