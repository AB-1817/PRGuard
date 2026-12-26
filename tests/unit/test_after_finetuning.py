import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "scripts"))

import after_finetuning as after  # noqa: E402


def test_unpacks_only_the_expected_files(tmp_path: Path) -> None:
    source = tmp_path / "llm_results.zip"
    wanted = [
        "results/llm/ft-q4_val.json",
        "runs/llm-eval/ft-q4_val.jsonl",
        "runs/llm/final/summary.json",
    ]
    with zipfile.ZipFile(source, "w") as archive:
        for name in [*wanted, "results/llm/base-zero_val.json", "results/llm/ft-q4/../../x.json"]:
            archive.writestr(name, "{}")
    out = tmp_path / "out"
    assert after.unpack(source, out) == wanted
    found = [p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()]
    assert sorted(found) == sorted(wanted)


def test_every_step_calls_an_existing_script() -> None:
    for _, (script, *_) in after.steps(Path("m.gguf")):
        assert (Path(after.__file__).parent / script).is_file()
