"""Run a repository's tests in Docker.

Two stages. The build stage installs dependencies and may use the network; it is given no
secrets. The test stage runs untrusted code with no network and no privileges.

The results are printed by the process that runs the untrusted tests, so a hostile pull request
can forge them. It can only mislead the report on itself, and nothing is merged on the result.
"""

import contextlib
import secrets
import subprocess
import tarfile
import tempfile
import threading
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, field
from pathlib import Path

BASE_IMAGE = (
    "python:3.11-slim@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d"
)
PYTEST = "pytest==9.2.0"
MAX_OUTPUT_BYTES = 2_000_000
NOBODY = "65534:65534"

DOCKERFILE = f"""FROM {BASE_IMAGE}
RUN pip install --no-cache-dir {PYTEST}
COPY repo /src
WORKDIR /src
RUN set -e; for f in requirements*.txt; do \\
      if [ -f "$f" ]; then pip install --no-cache-dir -r "$f"; fi; done
RUN if [ -f pyproject.toml ] || [ -f setup.py ]; then pip install --no-cache-dir -e . \\
      || echo "package not installed"; fi
"""


@dataclass(frozen=True)
class Limits:
    seconds: int = 120
    memory: str = "1g"
    cpus: str = "1"
    processes: int = 128
    workspace: str = "256m"  # tmpfs size; it counts towards the memory limit


@dataclass(frozen=True)
class Execution:
    exit_code: int | None  # None: killed for time or output
    output: str
    reason: str = ""


@dataclass(frozen=True)
class SuiteRun:
    outcomes: dict[str, str] | None  # test id -> passed, failed, error or skipped
    reason: str = ""  # why there are no outcomes
    log: str = field(default="", repr=False)


class SandboxError(Exception):
    pass


def run_flags(limits: Limits, workspace: Path | None) -> list[str]:
    flags = [
        "--network", "none",
        "--user", NOBODY,
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--read-only",
        "--tmpfs", f"/tmp:rw,nosuid,nodev,size={limits.workspace},mode=1777",
        "--memory", limits.memory,
        "--memory-swap", limits.memory,
        "--cpus", limits.cpus,
        "--pids-limit", str(limits.processes),
        "--ulimit", "nofile=1024:1024",
        "--ipc", "none",
        # Without this Docker also writes all output to a log file on the host, without limit.
        "--log-driver", "none",
        "--init",
        "--env", "HOME=/tmp",
        "--env", "PYTHONDONTWRITEBYTECODE=1",
    ]  # fmt: skip
    if workspace is not None:
        flags += ["--volume", f"{workspace.resolve()}:/workspace:ro"]
    return flags


def _docker(*args: str) -> None:
    """A clean-up command. It must never hang the review."""
    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
        subprocess.run(["docker", *args], capture_output=True, timeout=60)


def execute(
    image: str, command: list[str], limits: Limits, workspace: Path | None = None
) -> Execution:
    """Run one command in a locked-down container, bounding its time and its output."""
    name = f"prguard-{secrets.token_hex(8)}"
    argv = ["docker", "run", "--rm", "--name", name, *run_flags(limits, workspace), image, *command]
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    chunks: list[bytes] = []
    reason = ""

    def kill(why: str) -> None:
        nonlocal reason
        reason = reason or why
        # The client goes first. While it is still attached to a flood of output that nobody
        # reads, the daemon can block, and `docker kill` with it.
        process.kill()
        _docker("kill", name)

    timer = threading.Timer(limits.seconds, kill, ["time limit reached"])
    timer.start()
    try:
        assert process.stdout is not None
        size = 0
        while chunk := process.stdout.read(65536):
            size += len(chunk)
            if size > MAX_OUTPUT_BYTES:
                kill("output limit reached")
                break
            chunks.append(chunk)
        process.wait()
    finally:
        timer.cancel()
        _docker("rm", "-f", name)
    output = b"".join(chunks).decode("utf-8", "replace")
    return Execution(None if reason else process.returncode, output, reason)


def export_commit(repo: Path, sha: str, target: Path) -> None:
    """Write the files of a commit, without any `.git` directory."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".tar") as archive:
        path = Path(archive.name)
    try:
        subprocess.run(
            ["git", "-C", str(repo), "archive", "--format=tar", "-o", str(path), sha],
            check=True,
            capture_output=True,
        )
        with tarfile.open(path) as tar:
            tar.extractall(target, filter="data")  # rejects paths and links leading outside
    finally:
        path.unlink(missing_ok=True)


def build_image(repo_files: Path, seconds: int = 600) -> str:
    """Build the image with the repository's dependencies. Returns the image tag."""
    tag = f"prguard-tests:{secrets.token_hex(8)}"
    context = repo_files.parent
    if repo_files.name != "repo":
        raise ValueError("the files to build from must be in a directory named `repo`")
    dockerfile = context / "Dockerfile"  # ours, outside the repository's own files
    dockerfile.write_text(DOCKERFILE, encoding="utf-8", newline="\n")
    try:
        result = subprocess.run(
            ["docker", "build", "--quiet", "-t", tag, "-f", str(dockerfile), str(context)],
            capture_output=True,
            timeout=seconds,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError) as error:
        raise SandboxError(f"could not build the test image: {type(error).__name__}") from error
    if result.returncode != 0:
        tail = result.stderr.decode("utf-8", "replace")[-1000:]
        raise SandboxError(f"could not build the test image: {tail}")
    return tag


def remove_image(tag: str) -> None:
    _docker("rmi", "-f", tag)


def parse_junit(text: str) -> dict[str, str]:
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise ValueError("unexpected XML declarations in the test report")
    outcomes = {}
    for case in ElementTree.fromstring(text).iter("testcase"):
        key = f"{case.get('classname', '')}::{case.get('name', '')}"
        tags = {child.tag for child in case}
        if "failure" in tags:
            outcomes[key] = "failed"
        elif "error" in tags:
            outcomes[key] = "error"
        elif "skipped" in tags:
            outcomes[key] = "skipped"
        else:
            outcomes[key] = "passed"
    return outcomes


def make_readable(directory: Path) -> None:
    """The container's unprivileged user must be able to read the mounted files on Linux."""
    for path in [directory, *directory.rglob("*")]:
        if not path.is_symlink():
            path.chmod(path.stat().st_mode | (0o755 if path.is_dir() else 0o644))


def run_tests(image: str, workspace: Path, limits: Limits) -> SuiteRun:
    """Run pytest on a copy of `workspace`."""
    make_readable(workspace)
    marker = f"REPORT-{secrets.token_hex(8)}"
    script = (
        "mkdir /tmp/work && cp -r /workspace/. /tmp/work && cd /tmp/work && "
        "PYTHONPATH=/tmp/work:/tmp/work/src python -m pytest -q -p no:cacheprovider "
        "--junitxml=/tmp/report.xml; status=$?; "
        f"echo {marker}; cat /tmp/report.xml 2>/dev/null; exit $status"
    )
    result = execute(image, ["sh", "-c", script], limits, workspace)
    if result.exit_code is None:
        return SuiteRun(None, result.reason, result.output[-2000:])
    log, found, report = result.output.rpartition(f"{marker}\n")
    if not found or not report.strip():
        return SuiteRun(None, "the tests did not produce a report", result.output[-2000:])
    try:
        outcomes = parse_junit(report.strip())
    except (ValueError, ElementTree.ParseError):
        return SuiteRun(None, "the test report could not be read", log[-2000:])
    if not outcomes:
        return SuiteRun(None, "no tests were found", log[-2000:])
    return SuiteRun(outcomes, "", log[-2000:])
