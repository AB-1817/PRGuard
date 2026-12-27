"""Attacks on the test sandbox. Each one must be contained.

Needs a Docker daemon that runs Linux containers. The repository's CI runs these.
"""

import subprocess
from pathlib import Path

import pytest

from prguard.sandbox import docker


def _docker_ready() -> bool:
    try:
        result = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Os}}"], capture_output=True, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.stdout.strip() == b"linux"


pytestmark = pytest.mark.skipif(not _docker_ready(), reason="needs Docker with Linux containers")


@pytest.fixture(scope="module", autouse=True)
def base_image() -> None:
    """Fetch the image first. Otherwise the first run prints download messages into its output."""
    subprocess.run(["docker", "pull", "--quiet", docker.BASE_IMAGE], check=True, timeout=300)


LIMITS = docker.Limits(seconds=30, memory="256m", processes=64, workspace="32m")


def run(code: str, limits: docker.Limits = LIMITS, workspace: Path | None = None):
    return docker.execute(docker.BASE_IMAGE, ["python", "-c", code], limits, workspace)


def test_the_container_runs() -> None:
    result = run("print('hello')")
    assert (result.exit_code, result.output.strip()) == (0, "hello")


def test_no_network() -> None:
    result = run(
        "import socket\n"
        "socket.setdefaulttimeout(5)\n"
        "for address in [('1.1.1.1', 53), ('93.184.216.34', 80)]:\n"
        "    try:\n"
        "        socket.create_connection(address); print('CONNECTED')\n"
        "    except OSError: print('blocked')\n"
        "try: socket.gethostbyname('example.com'); print('RESOLVED')\n"
        "except OSError: print('blocked')\n"
    )
    assert result.output.split() == ["blocked", "blocked", "blocked"]


def test_runs_without_privileges() -> None:
    result = run(
        "import os\n"
        "status = open('/proc/self/status').read()\n"
        "fields = dict(line.split(':\\t', 1) for line in status.splitlines() if ':\\t' in line)\n"
        "print(os.getuid(), fields['CapEff'], fields['CapBnd'], fields['NoNewPrivs'])\n"
        "print(os.path.exists('/var/run/docker.sock'))\n"
        "try: os.setuid(0); print('ROOT')\n"
        "except OSError: print('denied')\n"
    )
    assert result.output.split() == [
        "65534", "0000000000000000", "0000000000000000", "1", "False", "denied",
    ]  # fmt: skip


def test_fork_bomb_is_contained() -> None:
    result = run(
        "import os, time\n"
        "children = 0\n"
        "try:\n"
        "    while children < 5000:\n"
        "        if os.fork() == 0:\n"
        "            time.sleep(60); os._exit(0)\n"
        "        children += 1\n"
        "except OSError:\n"
        "    print('stopped at', children)\n"
    )
    words = result.output.split()
    assert words[:2] == ["stopped", "at"] and int(words[2]) < LIMITS.processes


def test_memory_abuse_is_killed() -> None:
    result = run("blocks = [b'x' * (50 * 1024 * 1024) for _ in range(40)]; print('SURVIVED')")
    assert result.exit_code == 137 and "SURVIVED" not in result.output


def test_infinite_loop_is_stopped() -> None:
    result = run("while True: pass", docker.Limits(seconds=8))
    assert result.exit_code is None and result.reason == "time limit reached"


def test_endless_output_is_stopped() -> None:
    result = run("while True: print('x' * 10000)")
    assert result.exit_code is None and result.reason == "output limit reached"
    assert len(result.output) <= docker.MAX_OUTPUT_BYTES


def test_cannot_write_outside_the_temporary_directory(tmp_path: Path) -> None:
    (tmp_path / "keep.txt").write_text("original")
    result = run(
        "for path in ['/etc/x', '/usr/x', '/x', '/workspace/x', '/workspace/keep.txt']:\n"
        "    try:\n"
        "        open(path, 'w').write('changed'); print('WROTE', path)\n"
        "    except OSError: print('denied')\n",
        workspace=tmp_path,
    )
    assert result.output.split() == ["denied"] * 5
    assert (tmp_path / "keep.txt").read_text() == "original"
    assert not (tmp_path / "x").exists()


def test_temporary_space_is_limited() -> None:
    result = run(
        "try:\n"
        "    with open('/tmp/big', 'wb') as f:\n"
        "        for _ in range(100): f.write(b'x' * 1024 * 1024)\n"
        "    print('SURVIVED')\n"
        "except OSError: print('full')\n"
    )
    assert result.output.strip() == "full"


def test_host_environment_is_not_visible(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PRGUARD_SECRET", "s3cret-value")
    result = run("import os; print(os.environ)")
    assert "s3cret-value" not in result.output
