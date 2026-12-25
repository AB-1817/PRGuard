"""Post a review as pull request comments.

Runs in the `workflow_run` job, which can write comments. It never checks out or executes code
from the pull request. The artifact it reads was produced by a job the pull request's author can
influence, so it is validated, and the pull request and commit are confirmed with the GitHub API
against the run that triggered this job.
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Protocol

from pydantic import ValidationError

from prguard.github.comments import (
    SUMMARY_MARKER,
    file_line,
    finding_body,
    marker,
    summary_body,
)
from prguard.schemas import ReviewedFinding, ReviewResult

MAX_ARTIFACT_BYTES = 1_000_000
MAX_COMMENTS = 5
MAX_PAGES = 30
BOT = "github-actions[bot]"


class Rejected(Exception):
    """The artifact does not match the run. Nothing is posted."""


class Api(Protocol):
    def get(self, path: str) -> Any: ...

    def send(self, method: str, path: str, body: dict[str, Any]) -> Any: ...


class GitHub:
    def __init__(self, token: str, url: str = "https://api.github.com") -> None:
        self._token, self._url = token, url

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        request = urllib.request.Request(
            f"{self._url}{path}",
            data=None if body is None else json.dumps(body).encode(),
            method=method,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "prguard",
            },
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read() or b"null")

    def get(self, path: str) -> Any:
        return self._call("GET", path)

    def send(self, method: str, path: str, body: dict[str, Any]) -> Any:
        return self._call(method, path, body)


def paged(api: Api, path: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for page in range(1, MAX_PAGES + 1):
        batch = api.get(f"{path}?per_page=100&page={page}")
        items += batch
        if len(batch) < 100:
            break
    return items


def load_result(path: Path) -> ReviewResult:
    if path.is_symlink() or not path.is_file():
        raise Rejected("no review file")
    if path.stat().st_size > MAX_ARTIFACT_BYTES:
        raise Rejected("the review file is too large")
    try:
        result = ReviewResult.model_validate_json(path.read_bytes())
    except ValidationError as error:
        raise Rejected(f"the review file is not valid ({error.error_count()} errors)") from error
    if len(result.findings) > 50 or len(result.detector_scores) > 1000:
        raise Rejected("the review file has too many entries")
    return result


def confirm(api: Api, repository: str, result: ReviewResult, run: dict[str, Any]) -> None:
    """`run` is `github.event.workflow_run`, which the pull request cannot influence."""
    if run.get("event") != "pull_request":
        raise Rejected("the triggering run was not for a pull request")
    if result.head_sha != run.get("head_sha"):
        raise Rejected("the review is for another commit than the triggering run")
    if result.pr_number is None or result.pr_number <= 0:
        raise Rejected("no pull request number")
    pull = api.get(f"/repos/{repository}/pulls/{result.pr_number}")
    head_repository = (run.get("head_repository") or {}).get("full_name")
    if (
        pull["head"]["sha"] != run["head_sha"]
        or (pull["head"].get("repo") or {}).get("full_name") != head_repository
        or pull["base"]["repo"]["full_name"] != repository
        or pull["state"] != "open"
    ):
        raise Rejected("the pull request does not match the triggering run")


def diff_lines(patch: str) -> set[int]:
    """Line numbers of the new file that a review comment may be attached to."""
    lines: set[int] = set()
    number = 0
    for row in patch.split("\n"):
        if header := re.match(r"@@ -\S+ \+(\d+)", row):
            number = int(header.group(1))
        elif number and row[:1] in ("+", " "):
            lines.add(number)
            number += 1
    return lines


def _mine(comments: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Earlier PRGuard comments by their marker, which must be the very first line."""
    found = {}
    for comment in comments:
        first = (comment.get("body") or "").split("\n", 1)[0].strip()
        if (comment.get("user") or {}).get("login") == BOT and re.fullmatch(
            r"<!-- prguard:[\w]+ -->", first
        ):
            found[first] = comment
    return found


def post(api: Api, repository: str, result: ReviewResult, max_comments: int) -> None:
    number = result.pr_number
    base = f"/repos/{repository}"
    files = paged(api, f"{base}/pulls/{number}/files")
    # A pull request run uses the workflow files of the pull request, so one that edits them
    # can upload any result it likes. Nothing from such a run is posted.
    names = [n for f in files for n in (f["filename"], f.get("previous_filename") or "")]
    if any(name.startswith(".github/") for name in names):
        raise Rejected("the pull request changes files under .github/")
    changed = {f["filename"]: diff_lines(f.get("patch") or "") for f in files}
    # A finding about a file the pull request does not touch can only be forged or broken.
    findings = [f for f in result.findings if f.file_path in changed]
    findings.sort(key=lambda f: -f.detector_score)
    findings = findings[: max(0, min(max_comments, MAX_COMMENTS))]

    old_inline = _mine(paged(api, f"{base}/pulls/{number}/comments"))
    elsewhere: list[ReviewedFinding] = []
    posted: set[str] = set()
    for item in findings:
        key = marker(item)
        if key in posted:
            continue
        body = finding_body(item)
        if key in old_inline:
            api.send("PATCH", f"{base}/pulls/comments/{old_inline[key]['id']}", {"body": body})
            posted.add(key)
        elif file_line(item) in changed[item.file_path]:
            api.send(
                "POST",
                f"{base}/pulls/{number}/comments",
                {
                    "body": body,
                    "commit_id": result.head_sha,
                    "path": item.file_path,
                    "line": file_line(item),
                    "side": "RIGHT",
                },
            )
            posted.add(key)
        else:
            elsewhere.append(item)

    for key, comment in old_inline.items():
        if key not in posted:
            gone = f"{key}\nNot reported in the latest PRGuard review."
            api.send("PATCH", f"{base}/pulls/comments/{comment['id']}", {"body": gone})

    old_summary = _mine(paged(api, f"{base}/issues/{number}/comments")).get(SUMMARY_MARKER)
    body = summary_body(result, elsewhere, len(posted))
    if old_summary:
        api.send("PATCH", f"{base}/issues/comments/{old_summary['id']}", {"body": body})
    elif result.detector_scores:
        api.send("POST", f"{base}/issues/{number}/comments", {"body": body})


def main() -> int:
    repository = os.environ["GITHUB_REPOSITORY"]
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    api = GitHub(os.environ["GITHUB_TOKEN"])
    try:
        result = load_result(Path(os.environ["PRGUARD_RESULT"]))
        confirm(api, repository, result, event["workflow_run"])
        post(api, repository, result, int(os.environ.get("PRGUARD_MAX_COMMENTS", "5")))
    except Rejected as error:
        print(f"Nothing posted: {error}")
    except urllib.error.HTTPError as error:
        print(f"GitHub refused a request: {error.code} {error.reason}")
    return 0  # a problem here must never block a merge


if __name__ == "__main__":
    sys.exit(main())
