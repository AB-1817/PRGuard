"""Build the real-bug test set from BugsInPy. Test data only: never train or tune on it.

BugsInPy has no licence file, so its contents and the output stay local (under data/).
Usage: uv run --extra data python scripts/build_bugsinpy.py
"""

import io
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from prguard.data.code import behaviour, changed_line_numbers, dedent, parses
from prguard.data.mine import is_test_path
from prguard.diff.extract import changed_in_source, extract_functions
from prguard.schemas import FunctionSample

ROOT = Path(__file__).parents[1]


def fetch(url: str) -> bytes | None:
    request = urllib.request.Request(url, headers={"User-Agent": "dataset-builder"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return bytes(response.read())
    except (urllib.error.URLError, TimeoutError):
        return None


def setting(text: str, key: str) -> str:
    match = re.search(rf'^{key}\s*=\s*"?([^"\n]*?)"?\s*$', text, re.M)
    return match.group(1).strip() if match else ""


def read_bugs(archive: zipfile.ZipFile) -> list[dict]:
    """Only reads members into memory; nothing from the archive is written or run."""
    files = {name.split("/", 1)[1]: name for name in archive.namelist() if "/" in name}

    def text(path: str) -> str:
        return archive.read(files[path]).decode("utf-8", "replace") if path in files else ""

    bugs = []
    for path in sorted(files):
        match = re.fullmatch(r"projects/([^/]+)/bugs/(\d+)/bug\.info", path)
        if not match:
            continue
        project, number = match.groups()
        info, folder = text(path), path.rsplit("/", 1)[0]
        url = setting(text(f"projects/{project}/project.info"), "github_url").rstrip("/")
        changed = re.findall(r"^diff --git a/(\S+) b/\S+", text(f"{folder}/bug_patch.txt"), re.M)
        bugs.append(
            {
                "project": project,
                "number": int(number),
                "repo": "/".join(url.removesuffix(".git").split("/")[-2:]),
                "buggy": setting(info, "buggy_commit_id"),
                "fixed": setting(info, "fixed_commit_id"),
                "files": [f for f in changed if f.endswith(".py") and not is_test_path(f)],
            }
        )
    return bugs


def samples_for(bug: dict, skipped: Counter) -> list[FunctionSample]:
    found: list[FunctionSample] = []
    for path in bug["files"]:
        versions = []
        for commit in (bug["buggy"], bug["fixed"]):
            quoted = urllib.parse.quote(path)
            data = fetch(f"https://raw.githubusercontent.com/{bug['repo']}/{commit}/{quoted}")
            versions.append(None if data is None else data.decode("utf-8", "replace"))
        old, new = versions
        if old is None or new is None:
            skipped["file could not be downloaded"] += 1
            continue
        before: dict[str, list[str]] = {}
        for function in extract_functions(old):
            before.setdefault(function.qualname, []).append(function.code)
        for changed in changed_in_source(path, old, new):
            originals = before.get(changed.function_name, [])
            if changed.is_new or len(originals) != 1:
                skipped["new or ambiguous function"] += 1
                continue
            buggy, fixed = dedent(originals[0]), dedent(changed.code)
            if not (parses(buggy) and parses(fixed)):
                skipped["does not parse as Python 3"] += 1
                continue
            if behaviour(buggy) == behaviour(fixed):
                skipped["only comments or layout changed"] += 1
                continue
            pair = f"bugsinpy-{bug['project']}-{bug['number']}-{path}-{changed.function_name}"
            common = {
                "source": "bugsinpy",
                "repo_group": bug["repo"].lower(),
                "file_path": path,
                "function_name": changed.function_name,
                "pair_id": pair,
                "licence": f"see {bug['repo']}",
            }
            found.append(
                FunctionSample(
                    id=f"{pair}:1", code=buggy, label=1, fixed_code=fixed,
                    bug_lines=changed_line_numbers(buggy, fixed), **common,
                )
            )  # fmt: skip
            found.append(FunctionSample(id=f"{pair}:0", code=fixed, label=0, **common))
    return found


def main() -> None:
    commit = yaml.safe_load((ROOT / "configs" / "data.yaml").read_text())["bugsinpy_revision"]
    cache = ROOT / "data" / "raw" / f"bugsinpy-{commit[:12]}.zip"
    if not cache.exists():
        data = fetch(f"https://codeload.github.com/soarsmu/BugsInPy/zip/{commit}")
        if data is None:
            raise SystemExit("could not download BugsInPy")
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(data)
    with zipfile.ZipFile(io.BytesIO(cache.read_bytes())) as archive:
        bugs = read_bugs(archive)

    skipped: Counter = Counter()
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda bug: samples_for(bug, skipped), bugs))
    samples = [sample for group in results for sample in group]
    covered = sum(bool(group) for group in results)

    out = ROOT / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)
    table = [{**s.model_dump(mode="json"), "realistic": False} for s in samples]
    pq.write_table(pa.Table.from_pylist(table), out / "bugsinpy.parquet")
    summary = {
        "bugsinpy_commit": commit,
        "bugs_listed": len(bugs),
        "bugs_with_samples": covered,
        "samples": len(samples),
        "buggy_functions": sum(s.label for s in samples),
        "projects": len({s.repo_group for s in samples}),
        "skipped": dict(skipped),
    }
    (ROOT / "results" / "bugsinpy_report.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
