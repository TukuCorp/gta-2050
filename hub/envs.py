"""An adapter's own Python environment: build it, call it and ask its engine's version (T13)."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from hub import evidence
from hub.launch import basic_env, launch
from hub.loader import Adapter, refusal
from hub.runs import RunError

LOCK = "requirements.lock"
# Room for the hub's own words before the Evidence limit.
STDERR_TAIL = 3000
VERSION_TIMEOUT = 60
# An engine version is a short label; more is noise (T14).
VERSION_LIMIT = 200
_ENV_LOCKS: dict[str, threading.Lock] = {}


def tail(text: str) -> str:
    return text.strip()[-STDERR_TAIL:] or "nothing on stderr"


def adapter_python(adapter: Adapter, data_root: Path) -> Path:
    """The adapter's interpreter, rebuilt when its lock, its folder or the hub's Python changes."""
    # Background runs of one adapter share its environment, so only one may build it.
    with _ENV_LOCKS.setdefault(adapter.manifest["name"], threading.Lock()):
        return _build_env(adapter, data_root)


def _child_stdout(argv: list[str]) -> str:
    """A build step's stdout. UTF-8 stdio without forcing UTF-8 mode on pip's system config."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(
        argv, check=True, capture_output=True, env=env, encoding="utf-8", errors="replace"
    ).stdout


def _build_env(adapter: Adapter, data_root: Path) -> Path:
    name = adapter.manifest["name"]
    lock = adapter.folder / LOCK
    if not lock.is_file():
        raise RunError(f"{name}: no {LOCK} in the adapter folder")
    pinned = lock.read_bytes()
    env = data_root / "envs" / name
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    stamp = env / "gta-env.json"
    wanted = {
        "lock_sha256": hashlib.sha256(pinned).hexdigest(),
        "folder": str(adapter.folder.resolve()),
        "python": sys.version,
    }
    try:
        if python.is_file() and json.loads(stamp.read_text(encoding="utf-8")) == wanted:
            return python
    except (OSError, ValueError):
        pass
    shutil.rmtree(env, ignore_errors=True)
    pip = [str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
    pip += ["--require-hashes", "--only-binary=:all:", "-r", str(lock)]
    # As ASCII JSON, so the path survives whichever encoding the -I child prints in.
    code = "import json, sysconfig; print(json.dumps(sysconfig.get_path('purelib')))"
    purelib = [str(python), "-I", "-c", code]
    try:
        if pinned:
            _child_stdout([sys.executable, "-m", "venv", str(env)])
            _child_stdout(pip)
        else:  # nothing to install, and adding pip takes most of the build
            _child_stdout([sys.executable, "-m", "venv", "--without-pip", str(env)])
        site = json.loads(_child_stdout(purelib))
    except subprocess.CalledProcessError as exc:
        stderr = tail(evidence.without_home(exc.stderr))
        raise RunError(f"{name}: building its environment failed: {stderr}") from exc
    except ValueError as exc:
        raise RunError(f"{name}: building its environment failed: invalid purelib output") from exc
    if not isinstance(site, str) or not site:
        raise RunError(f"{name}: building its environment failed: purelib printed {site!r}")
    # How adapter code reaches sys.path under -I, which still reads .pth files (ADR 0011).
    Path(site, f"gta_{name}.pth").write_text(wanted["folder"], encoding="utf-8")
    stamp.write_text(json.dumps(wanted), encoding="utf-8")
    return python


def python_argv(adapter: Adapter, python: Path, args: list[str]) -> list[str]:
    """The adapter's command under its own `python -I -X utf8` (T13; UTF-8 `.pth` on 3.11)."""
    return [str(python), "-I", "-X", "utf8", *adapter.manifest["command"][1:], *args]


def declared_secrets(adapter: Adapter) -> dict[str, str]:
    names = [secret["env"] for secret in adapter.manifest.get("secrets", [])]
    return {name: os.environ[name] for name in names if name in os.environ}


def child_env(secrets: dict[str, str], program: Path) -> dict[str, str]:
    """An allowlist: OS basics plus the declared secrets."""
    return basic_env() | {"PATH": str(program.parent)} | secrets


def engine_version(adapter: Adapter, data_root: Path) -> str:
    """The adapter's `version` command, launched like a run (T13); raises redacted RunError
    on failure."""
    name = adapter.manifest["name"]
    secrets = declared_secrets(adapter)
    redact = evidence.Redactor(secrets.values())
    try:
        if (refused := refusal(adapter, data_root)) is not None:
            raise RunError(refused)
        python = adapter_python(adapter, data_root)
        if (refused := refusal(adapter, data_root)) is not None:
            raise RunError(refused)
        argv = python_argv(adapter, python, ["version"])
        proc = launch(argv, child_env(secrets, python), python.parent, VERSION_TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        raise RunError(f"{name}: `version` passed its {VERSION_TIMEOUT} s timeout") from exc
    # An unwritable data root or a broken interpreter is a failed check, not a crash; pip output
    # can echo an index URL that carries a secret.
    except (RunError, OSError) as exc:
        raise RunError(redact.error(str(exc))) from exc
    stderr = tail(redact.error(proc.stderr))
    try:
        version = json.loads(proc.stdout)["engine_version"]
    except (ValueError, KeyError, TypeError) as exc:
        raise RunError(f"{name}: `version` printed no engine version: {stderr}") from exc
    if proc.returncode != 0:
        raise RunError(f"{name}: `version` exited with code {proc.returncode}: {stderr}")
    return redact.error(str(version))[:VERSION_LIMIT]
