"""Run the tests before and after a fix and name the outcome.

verified    a test that failed before now passes, and nothing that passed now fails
tests_pass  all tests pass, but they also passed before, so the fix is not proven
failed      the fix does not apply, or a test that passed before no longer does
untested    no usable tests, the environment could not be built, or tests that already
            failed still fail
"""

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType

from prguard.diff.extract import ChangedFunction
from prguard.sandbox import docker
from prguard.sandbox.apply import DoesNotApply, apply_fix
from prguard.schemas import VerificationStatus


@dataclass(frozen=True)
class Verification:
    status: VerificationStatus
    reason: str
    log: str = ""  # output of the failing run, for one repair attempt


def decide(before: docker.SuiteRun, after: docker.SuiteRun) -> Verification:
    if before.outcomes is None:
        return Verification(VerificationStatus.UNTESTED, before.reason or "no usable tests")
    if after.outcomes is None:
        return Verification(VerificationStatus.FAILED, f"with the fix, {after.reason}", after.log)
    broke = [
        name
        for name, result in before.outcomes.items()
        if result == "passed" and after.outcomes.get(name) != "passed"
    ]
    if broke:
        return Verification(
            VerificationStatus.FAILED, f"{len(broke)} passing test(s) no longer pass", after.log
        )
    fixed = [
        name
        for name, result in before.outcomes.items()
        if result in ("failed", "error") and after.outcomes.get(name) == "passed"
    ]
    if fixed:
        return Verification(VerificationStatus.VERIFIED, f"{len(fixed)} failing test(s) now pass")
    results = set(after.outcomes.values())
    if "passed" in results and results <= {"passed", "skipped"}:
        return Verification(
            VerificationStatus.TESTS_PASS, "all tests pass, as they did before the fix"
        )
    return Verification(
        VerificationStatus.UNTESTED, "tests that already failed still fail", after.log
    )


class Verifier:
    """One image and one baseline run per review, then one run per fix."""

    def __init__(self, repo: Path, sha: str, limits: docker.Limits) -> None:
        self._repo, self._sha, self._limits = repo, sha, limits
        self._directory: tempfile.TemporaryDirectory[str] | None = None
        self._image = ""
        self._before: docker.SuiteRun | None = None

    def __enter__(self) -> "Verifier":
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        value: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        if self._image:
            docker.remove_image(self._image)
        if self._directory:
            self._directory.cleanup()

    def _prepare(self) -> docker.SuiteRun:
        if self._before is not None:
            return self._before
        self._directory = tempfile.TemporaryDirectory(prefix="prguard-")
        files = Path(self._directory.name) / "repo"
        files.mkdir()
        try:
            docker.export_commit(self._repo, self._sha, files)
            self._image = docker.build_image(files)
            self._before = docker.run_tests(self._image, files, self._limits)
        except docker.SandboxError:
            self._before = docker.SuiteRun(None, "the test environment could not be built")
        except (OSError, ValueError) as error:
            self._before = docker.SuiteRun(None, f"the sandbox failed: {type(error).__name__}")
        return self._before

    def verify(self, function: ChangedFunction, fixed_function: str) -> Verification:
        before = self._prepare()
        if before.outcomes is None:
            return Verification(VerificationStatus.UNTESTED, before.reason)
        assert self._directory is not None
        root = Path(self._directory.name)
        workspace = root / "patched"
        shutil.rmtree(workspace, ignore_errors=True)
        shutil.copytree(root / "repo", workspace, symlinks=True)
        target = workspace / function.file_path
        if target.is_symlink() or not target.resolve().is_relative_to(workspace.resolve()):
            return Verification(VerificationStatus.UNTESTED, "the file is outside the workspace")
        source = target.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        try:
            patched = apply_fix(source, function.start_line, function.end_line, fixed_function)
        except DoesNotApply as error:
            return Verification(VerificationStatus.FAILED, str(error), str(error))
        target.write_text(patched, encoding="utf-8", newline="\n")
        return decide(before, docker.run_tests(self._image, workspace, self._limits))
