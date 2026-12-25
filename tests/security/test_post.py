"""The posting job against hostile artifacts, with a fake GitHub."""

import json
from pathlib import Path
from typing import Any

import pytest

from prguard.github.comments import SUMMARY_MARKER, marker
from prguard.github.post import (
    BOT,
    MAX_ARTIFACT_BYTES,
    Rejected,
    confirm,
    diff_lines,
    load_result,
    post,
)
from prguard.schemas import (
    BugType,
    DetectorScore,
    Finding,
    ReviewedFinding,
    ReviewResult,
    Severity,
    VerificationStatus,
)

SHA = "a" * 40
PATCH = "@@ -1,2 +1,3 @@\n def f():\n-    return 1\n+    x = 1\n+    return x\n"


def finding(path: str = "a.py", name: str = "f", line: int = 2, score: float = 0.5):
    return ReviewedFinding(
        file_path=path,
        function_name=name,
        start_line=1,
        end_line=3,
        detector_score=score,
        finding=Finding(
            has_bug=True,
            bug_type=BugType.OTHER,
            line=line,
            severity=Severity.LOW,
            explanation="why",
            fixed_function="def f():\n    return 2",
        ),
        original_function="def f():\n    return 1",
    )


def result(*findings: ReviewedFinding, **changes: Any) -> ReviewResult:
    values: dict[str, Any] = {
        "pr_number": 7,
        "head_sha": SHA,
        "findings": list(findings),
        "detector_scores": [
            DetectorScore(file_path="a.py", function_name="f", score=0.5, selected=True)
        ],
        "verification_status": VerificationStatus.UNTESTED,
        "runtime_seconds": 1,
        "model_versions": {},
        "truncated": False,
    }
    return ReviewResult(**(values | changes))


RUN = {"event": "pull_request", "head_sha": SHA, "head_repository": {"full_name": "fork/repo"}}
PULL = {
    "state": "open",
    "head": {"sha": SHA, "repo": {"full_name": "fork/repo"}},
    "base": {"repo": {"full_name": "me/repo"}},
}


class FakeApi:
    def __init__(self, inline: list | None = None, issue: list | None = None, **pull: Any):
        self.inline, self.issue, self.sent = inline or [], issue or [], []
        self.files = [{"filename": "a.py", "patch": PATCH}]
        self.pull = PULL | pull

    def get(self, path: str) -> Any:
        path = path.split("?")[0]
        if path.endswith("/pulls/7"):
            return self.pull
        if path.endswith("/files"):
            return self.files
        return self.inline if path.endswith("/pulls/7/comments") else self.issue

    def send(self, method: str, path: str, body: dict) -> None:
        self.sent.append((method, path, body))


def test_a_matching_review_is_accepted() -> None:
    confirm(FakeApi(), "me/repo", result(), RUN)


@pytest.mark.parametrize(
    ("changes", "run", "pull"),
    [
        ({"head_sha": "b" * 40}, {}, {}),  # another commit
        ({"pr_number": None}, {}, {}),
        ({}, {"event": "push"}, {}),
        ({}, {"head_repository": {"full_name": "other/repo"}}, {}),  # someone else's PR number
        ({}, {}, {"head": {"sha": "b" * 40, "repo": {"full_name": "fork/repo"}}}),
        ({}, {}, {"base": {"repo": {"full_name": "other/repo"}}}),
        ({}, {}, {"state": "closed"}),
    ],
)
def test_a_review_that_does_not_match_the_run_is_refused(changes, run, pull) -> None:
    with pytest.raises(Rejected):
        confirm(FakeApi(**pull), "me/repo", result(**changes), RUN | run)


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        "{}",
        json.dumps({**json.loads(result().model_dump_json()), "extra": 1}),
        " " * (MAX_ARTIFACT_BYTES + 1),
    ],
)
def test_a_bad_artifact_is_refused(tmp_path: Path, content: str) -> None:
    path = tmp_path / "review.json"
    path.write_text(content)
    with pytest.raises(Rejected):
        load_result(path)


def test_diff_lines_are_the_new_side_of_the_patch() -> None:
    assert diff_lines(PATCH) == {1, 2, 3}


def test_comments_go_on_diff_lines_and_the_rest_in_the_summary() -> None:
    api = FakeApi()
    outside = finding(name="g", line=1, score=0.4)
    outside = outside.model_copy(update={"start_line": 40, "end_line": 42})
    post(api, "me/repo", result(finding(), outside), 5)
    [(_, path, inline), (_, _, summary)] = api.sent
    assert path.endswith("/pulls/7/comments") and inline["line"] == 2
    assert inline["commit_id"] == SHA and "a.py:40" in summary["body"]


def test_findings_about_other_files_are_dropped() -> None:
    api = FakeApi()
    post(api, "me/repo", result(finding(path=".github/workflows/x.yml")), 5)
    assert [path for _, path, _ in api.sent] == ["/repos/me/repo/issues/7/comments"]


def test_at_most_five_comments_highest_score_first() -> None:
    api = FakeApi()
    many = [finding(name=f"f{n}", score=n / 10) for n in range(9)]
    post(api, "me/repo", result(*many), 100)
    inline = [b for _, p, b in api.sent if p.endswith("/pulls/7/comments")]
    assert len(inline) == 5 and "f8" in inline[0]["body"]


def test_earlier_comments_are_updated_not_duplicated() -> None:
    kept, gone = finding(), finding(name="old")
    bot = {"login": BOT}
    api = FakeApi(
        inline=[
            {"id": 1, "user": bot, "body": f"{marker(kept)}\nx"},
            {"id": 2, "user": bot, "body": f"{marker(gone)}\nx"},
        ],
        issue=[{"id": 3, "user": bot, "body": f"{SUMMARY_MARKER}\nx"}],
    )
    post(api, "me/repo", result(kept), 5)
    assert [(m, p.rsplit("/", 1)[-1]) for m, p, _ in api.sent] == [
        ("PATCH", "1"), ("PATCH", "2"), ("PATCH", "3"),
    ]  # fmt: skip
    assert "Not reported" in api.sent[1][2]["body"]


def test_another_users_comment_with_the_marker_is_left_alone() -> None:
    api = FakeApi(issue=[{"id": 3, "user": {"login": "attacker"}, "body": SUMMARY_MARKER}])
    post(api, "me/repo", result(finding()), 5)
    assert all(method == "POST" for method, _, _ in api.sent)


@pytest.mark.parametrize(
    "extra",
    [
        {"filename": ".github/workflows/prguard.yml"},
        {"filename": "old.yml", "previous_filename": ".github/workflows/prguard.yml"},
    ],
)
def test_nothing_is_posted_when_the_workflows_were_changed(extra: dict) -> None:
    api = FakeApi()
    api.files = [*api.files, extra]
    with pytest.raises(Rejected):
        post(api, "me/repo", result(finding()), 5)
    assert api.sent == []
