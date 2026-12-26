import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "scripts"))

import train_final_runs as final  # noqa: E402

# Stands in for train_detector.py: writes the files a run leaves behind.
FAKE = """
import sys
from pathlib import Path
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
with (out.parent / "calls.txt").open("a") as calls:
    calls.write(out.name + "\\n")
if out.name == sys.argv[2]:
    sys.exit("broken on purpose")
for name in ("best.pt", "last.pt", "metrics.json"):
    (out / name).write_text(name)
"""


def start(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, broken: str = "") -> list[str]:
    def fake(name: str, data: Path, out: Path) -> list[str]:
        return [sys.executable, "-c", FAKE, str(out / name), broken]

    out = tmp_path / "runs"
    (out / "calls.txt").unlink(missing_ok=True)
    monkeypatch.setattr(final, "command", fake)
    arguments = ["x", "--data", "none", "--save", str(tmp_path / "drive"), "--out", str(out)]
    monkeypatch.setattr(sys, "argv", arguments)
    final.main()
    calls = out / "calls.txt"
    return calls.read_text().split() if calls.exists() else []


def test_saves_every_run_without_the_resume_file(tmp_path: Path, monkeypatch) -> None:
    assert start(tmp_path, monkeypatch) == list(final.SEEDS)
    for name in final.SEEDS:
        with zipfile.ZipFile(tmp_path / "drive" / f"{name}.zip") as archive:
            assert set(archive.namelist()) == {
                "runs/chosen.json",
                f"runs/{name}.log",
                f"runs/{name}/best.pt",
                f"runs/{name}/metrics.json",
            }


def test_second_start_trains_only_what_is_missing_or_damaged(tmp_path: Path, monkeypatch) -> None:
    start(tmp_path, monkeypatch)
    first, second, third = (tmp_path / "drive" / f"{name}.zip" for name in final.SEEDS)
    second.unlink()
    third.write_bytes(third.read_bytes()[:100])  # the session ended during the copy
    assert start(tmp_path, monkeypatch) == ["final-seed14", "final-seed15"]
    assert zipfile.is_zipfile(first) and zipfile.is_zipfile(third)


def test_a_failing_run_is_tried_twice_and_not_saved(tmp_path: Path, monkeypatch) -> None:
    with pytest.raises(SystemExit, match="broken on purpose"):
        start(tmp_path, monkeypatch, broken="final-seed14")
    assert (tmp_path / "runs" / "calls.txt").read_text().split()[1:] == ["final-seed14"] * 2
    assert [p.name for p in (tmp_path / "drive").iterdir()] == ["bce-both-window.zip"]


def test_settings_match_the_first_session() -> None:
    results = Path(__file__).parents[2] / "results" / "detector"
    for name, seed in final.SEEDS.items():
        saved = json.loads((results / f"{name}_val.json").read_text(encoding="utf-8"))
        assert (saved["seed"], saved["loss"], saved["truncation"]) == (seed, "bce", "window")
