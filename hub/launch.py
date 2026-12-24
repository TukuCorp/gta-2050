"""Child process launch: an allowlisted environment, no shell and a full tree kill (T1)."""

import os
import signal
import subprocess
import sys
from pathlib import Path

# The OS basics a child process needs; the hub sets PATH itself (spec/README.md).
BASICS = ("SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE")


def basic_env() -> dict[str, str]:
    """The OS basics a child Python needs; never the hub's whole environment."""
    return {key: os.environ[key] for key in BASICS if key in os.environ}


def launch(
    argv: list[str], env: dict[str, str], cwd: Path, timeout: int, stdin: str | None = None
) -> subprocess.CompletedProcess[str]:
    """`argv` with an allowlisted environment and no shell (T1), fed `stdin` if given. On
    timeout the whole process tree is killed and TimeoutExpired raised."""
    with subprocess.Popen(
        argv,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL if stdin is None else subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
        start_new_session=True,  # POSIX: its own process group, so _kill_tree reaches it all
    ) as proc:
        try:
            stdout, stderr = proc.communicate(stdin, timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            proc.communicate()
            raise
    return subprocess.CompletedProcess(proc.args, proc.returncode, stdout, stderr)


def _kill_tree(proc: subprocess.Popen[str]) -> None:
    """Kill the adapter and every process it started: one left holding the pipes would hang us."""
    if sys.platform == "win32":
        taskkill = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "taskkill.exe"
        subprocess.run([str(taskkill), "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        os.killpg(proc.pid, signal.SIGKILL)
