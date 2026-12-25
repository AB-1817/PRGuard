"""Rules the workflow files must keep."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[2]
FILES = [
    ROOT / "action.yml",
    ROOT / "post" / "action.yml",
    *(ROOT / ".github" / "workflows").glob("*.yml"),
    *(ROOT / "templates").glob("*.yml"),
]
OWN = "AB-1817/PRGuard"


def load(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if True in data:  # YAML reads the key `on` as a boolean
        data["on"] = data.pop(True)
    return data


def steps(data: dict) -> list[dict]:
    if "runs" in data:
        return data["runs"]["steps"]
    return [step for job in data["jobs"].values() for step in job.get("steps", [])]


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_third_party_actions_are_pinned_to_a_commit(path: Path) -> None:
    for step in steps(load(path)):
        uses = step.get("uses")
        if uses and not uses.startswith(OWN):
            assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", uses), uses


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_nothing_uses_pull_request_target(path: Path) -> None:
    assert "pull_request_target" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("folder", [".github/workflows", "templates"])
def test_the_review_job_cannot_write(folder: str) -> None:
    data = load(ROOT / folder / "review.yml")
    assert set(data["on"]) == {"pull_request"}
    assert data["permissions"] == {"contents": "read"}
    assert "secrets." not in (ROOT / folder / "review.yml").read_text(encoding="utf-8")


def test_the_posting_job_never_touches_pull_request_code() -> None:
    for path in (ROOT / "templates" / "post-comments.yml", ROOT / "post" / "action.yml"):
        used = [step.get("uses", "") for step in steps(load(path))]
        assert not any("checkout" in u or "actions/cache" in u for u in used)
    assert set(load(ROOT / "templates" / "post-comments.yml")["on"]) == {"workflow_run"}


def test_values_from_the_event_are_not_pasted_into_shell_scripts() -> None:
    for path in FILES:
        for step in steps(load(path)):
            assert "${{" not in step.get("run", ""), path
