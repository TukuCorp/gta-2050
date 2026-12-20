"""Run an adapter: its own environment, an isolated interpreter, an allowlisted environment and
no shell (threat model T1, T3 and T13), then write its Evidence record."""

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
from collections.abc import Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from hub import evidence, runs
from hub.loader import Adapter, refusal, schema_error, spec_schema
from hub.runs import InputError
from hub.staging import stage_inputs

LOCK = "requirements.lock"
# Room for the hub's own words before the Evidence limit.
STDERR_TAIL = 3000
VERSION_TIMEOUT = 60
# An engine version is a short label; more is noise (T14).
VERSION_LIMIT = 200
# The OS basics a child process needs; the hub sets PATH itself (spec/README.md).
BASICS = ("SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE")
# Engines are CPU-bound and an agent rarely needs more in flight at once.
WORKERS = 4
# "nobody", where the invoking user cannot be mapped into the container (spec/README.md).
NOBODY = "65534:65534"
_ENV_LOCKS: dict[str, threading.Lock] = {}


class RunError(Exception):
    """The adapter's environment or runtime is unusable."""


@dataclass(frozen=True)
class Run:
    folder: Path
    evidence: dict[str, Any]


def _tail(text: str) -> str:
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
    env = data_root / "envs" / name
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    stamp = env / "gta-env.json"
    wanted = {
        "lock_sha256": hashlib.sha256(lock.read_bytes()).hexdigest(),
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
        _child_stdout([sys.executable, "-m", "venv", str(env)])
        _child_stdout(pip)
        site = json.loads(_child_stdout(purelib))
    except subprocess.CalledProcessError as exc:
        stderr = _tail(evidence.without_home(exc.stderr))
        raise RunError(f"{name}: building its environment failed: {stderr}") from exc
    except ValueError as exc:
        raise RunError(f"{name}: building its environment failed: invalid purelib output") from exc
    if not isinstance(site, str) or not site:
        raise RunError(f"{name}: building its environment failed: purelib printed {site!r}")
    # How adapter code reaches sys.path under -I, which still reads .pth files (ADR 0011).
    Path(site, f"gta_{name}.pth").write_text(wanted["folder"], encoding="utf-8")
    stamp.write_text(json.dumps(wanted), encoding="utf-8")
    return python


def engine_version(adapter: Adapter, data_root: Path) -> str:
    """The adapter's `version` command, in its own environment and launched like a run (T13).

    Raises RunError, with secrets and the home path removed, when that fails.
    """
    name = adapter.manifest["name"]
    secrets = _secrets(adapter)
    redact = evidence.Redactor(secrets.values())
    try:
        if (refused := refusal(adapter, data_root)) is not None:
            raise RunError(refused)
        python = adapter_python(adapter, data_root)
        if (refused := refusal(adapter, data_root)) is not None:
            raise RunError(refused)
        argv = _python_argv(adapter, python, ["version"])
        proc = launch(argv, _child_env(secrets, python), python.parent, VERSION_TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        raise RunError(f"{name}: `version` passed its {VERSION_TIMEOUT} s timeout") from exc
    # An unwritable data root or a broken interpreter is a failed check, not a crash; pip output
    # can echo an index URL that carries a secret.
    except (RunError, OSError) as exc:
        raise RunError(redact.error(str(exc))) from exc
    stderr = _tail(redact.error(proc.stderr))
    try:
        version = json.loads(proc.stdout)["engine_version"]
    except (ValueError, KeyError, TypeError) as exc:
        raise RunError(f"{name}: `version` printed no engine version: {stderr}") from exc
    if proc.returncode != 0:
        raise RunError(f"{name}: `version` exited with code {proc.returncode}: {stderr}")
    return redact.error(str(version))[:VERSION_LIMIT]


def _python_argv(adapter: Adapter, python: Path, args: list[str]) -> list[str]:
    """The adapter's command under its own `python -I -X utf8` (T13; UTF-8 `.pth` on 3.11)."""
    return [str(python), "-I", "-X", "utf8", *adapter.manifest["command"][1:], *args]


def docker_argv(
    adapter: Adapter,
    folder: Path,
    data_root: Path,
    used: list[dict[str, str]],
    secret_names: Sequence[str],
    args: list[str],
) -> list[str]:
    """The fixed outer line (spec/README.md, T12): no manifest value comes before `--`, and a
    secret goes by name so its value never appears in the argv."""
    user = f"{os.getuid()}:{os.getgid()}" if sys.platform == "linux" else NOBODY
    if user.startswith("0:"):
        raise RunError("the hub runs as root, so its containers would too; run it as a user")
    argv = ["docker", "run", "--rm", "--pull=never", "--network=none", "--read-only"]
    argv += ["--tmpfs", "/tmp", "--cap-drop=ALL", "--security-opt=no-new-privileges"]
    # Named after the run, so a timeout can kill the container and not only its CLI.
    argv += ["--user", user, "--workdir", "/run", "--name", f"gta-{folder.name}"]
    mounts = [
        f"type=bind,source={folder},target=/run",
        f"type=bind,source={adapter.folder.resolve()},target=/adapter,readonly",
    ]
    for file in used:
        copy = data_root / "inputs" / file["sha256"] / PurePosixPath(file["path"]).name
        mounts.append(f"type=bind,source={copy},target={container_path(file)},readonly")
    if any(mount.count(",") != 2 + mount.endswith(",readonly") for mount in mounts):
        raise RunError("a docker --mount cannot take a path with a comma; move the folder")
    for mount in dict.fromkeys(mounts):  # two fields can stage the same bytes
        argv += ["--mount", mount]
    for name in secret_names:
        argv += ["--env", name]
    return [*argv, "--", adapter.manifest["runtime"]["image"], *adapter.manifest["command"], *args]


def container_path(file: dict[str, str]) -> str:
    """Where a staged copy appears inside the container: read-only, under /inputs."""
    return f"/inputs/{file['sha256']}/{PurePosixPath(file['path']).name}"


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


def _secrets(adapter: Adapter) -> dict[str, str]:
    names = [secret["env"] for secret in adapter.manifest.get("secrets", [])]
    return {name: os.environ[name] for name in names if name in os.environ}


def basic_env() -> dict[str, str]:
    """The OS basics a child Python needs; never the hub's whole environment."""
    return {key: os.environ[key] for key in BASICS if key in os.environ}


def _child_env(secrets: dict[str, str], program: Path) -> dict[str, str]:
    """An allowlist: OS basics plus the declared secrets."""
    env = basic_env()
    env["PATH"] = str(program.parent)
    return env | secrets


def _command(pending: "Pending", secrets: dict[str, str]) -> tuple[list[str], dict[str, str]]:
    """The run's argv and environment: the adapter's own `python -I`, or the docker line."""
    adapter, folder, run_type = pending.adapter, pending.folder, pending.spec["name"]
    args = ["run", "--run-type", run_type, "--input", runs.INPUT, "--out"]
    if adapter.manifest["runtime"]["kind"] != "docker":
        python = adapter_python(adapter, pending.data_root)
        return _python_argv(adapter, python, [*args, str(folder)]), _child_env(secrets, python)
    docker = shutil.which("docker")
    if docker is None:
        raise RunError(f"{adapter.manifest['name']}: docker is not on PATH")
    used = pending.used[1:]  # the staged files; the first entry is the run's own input.json
    argv = docker_argv(adapter, folder, pending.data_root, used, list(secrets), [*args, "/run"])
    return [docker, *argv[1:]], _child_env(secrets, Path(docker))


def _result_problem(
    adapter: Adapter,
    spec: dict[str, Any],
    output: dict[str, Any],
    folder: Path,
    redact: evidence.Redactor,
) -> str | None:
    """Why a succeeded run's result cannot be recorded, or None (T14)."""
    error = schema_error(adapter.schemas[spec["result_schema"]], output["normalized_result"])
    if error is not None:
        return f"the adapter's result does not match its result schema: {error}"
    if redact.in_key(output["normalized_result"]):
        return "the adapter's result has a declared secret in a field name"
    raw = output["raw_result"]
    if redact.found_in(raw["path"].encode()) or redact.found_in(raw["media_type"].encode()):
        return "the adapter's raw result metadata contains a declared secret"
    try:
        data = runs.raw_file("raw result", folder, raw)
    except InputError as exc:
        return f"the adapter's {exc}"
    # The hub cannot redact the file without breaking its hash, so it refuses it (T4).
    if redact.found_in(data):
        return f"the adapter's raw result {raw['path']} contains a declared secret"
    return None


def _kill_tree(proc: subprocess.Popen[str]) -> None:
    """Kill the adapter and every process it started: one left holding the pipes would hang us."""
    if sys.platform == "win32":
        taskkill = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "taskkill.exe"
        subprocess.run([str(taskkill), "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        os.killpg(proc.pid, signal.SIGKILL)


@dataclass(frozen=True)
class Pending:
    """A run whose inputs passed and are staged, with its folder made; the engine has not run."""

    adapter: Adapter
    spec: dict[str, Any]
    data_root: Path
    checks: Path | None
    folder: Path
    used: list[dict[str, str]]
    lineage: list[str]

    @property
    def run_id(self) -> str:
        return self.folder.name


def run_type_spec(adapter: Adapter, run_type: str) -> dict[str, Any]:
    spec = next((rt for rt in adapter.manifest["run_types"] if rt["name"] == run_type), None)
    if spec is None:
        raise InputError(f"{adapter.manifest['name']} has no run type {run_type}")
    return spec


def _complete(pending: Pending) -> Run:
    """Run the engine to completion and write the Evidence record; every outcome is a Run."""
    adapter, spec, folder = pending.adapter, pending.spec, pending.folder
    run_type = spec["name"]
    secrets = _secrets(adapter)
    redact = evidence.Redactor(secrets.values())
    started_at = evidence.now()

    def ended(output: dict[str, Any] | None, error: str | None = None) -> Run:
        record = evidence.record(
            adapter,
            redact,
            run_id=pending.run_id,
            run_type=run_type,
            started_at=started_at,
            output=output,
            error=error,
            used=pending.used,
            lineage=pending.lineage,
        )
        runs.write_record(folder, record)
        return Run(folder, record)

    if (refused := refusal(adapter, pending.checks)) is not None:
        return ended(None, refused)  # before the build, so a refused mod installs nothing
    try:
        argv, env = _command(pending, secrets)
    except RunError as exc:
        return ended(None, str(exc))
    if (refused := refusal(adapter, pending.checks)) is not None:
        return ended(None, refused)  # again next to launch: a build can take minutes
    timeout = spec["timeout_seconds"]
    try:
        proc = launch(argv, env, folder, timeout)
    except subprocess.TimeoutExpired:
        if adapter.manifest["runtime"]["kind"] == "docker":  # the container outlives its CLI
            subprocess.run([argv[0], "kill", f"gta-{folder.name}"], env=env, capture_output=True)
        return ended(None, f"the adapter passed its {timeout} s timeout")
    # Redacted before _tail cuts it, so no part of a secret survives the cut.
    stderr = _tail(redact.error(proc.stderr))
    if proc.returncode != 0:
        return ended(None, f"the adapter crashed: {stderr}")
    try:
        output = json.loads(proc.stdout)
    except ValueError:
        return ended(None, f"the adapter printed no run output: {stderr}")
    error = schema_error(spec_schema("run-output"), output)
    if error is not None:
        return ended(None, f"the adapter's run output is invalid: {error}")
    if output["status"] == "failed":
        return ended(output, output["error"]["message"])
    return ended(output, _result_problem(adapter, spec, output, folder, redact))


class Runner:
    """The one way to start, watch and read runs: inputs are checked when a run starts, the
    engine runs on a worker thread, and the state stays in this process (ADR 0014)."""

    def __init__(self, data_root: Path, inputs_folder: Path, checking: bool = False) -> None:
        """`checking` only for `gta check`, which runs a mod before it has a pass."""
        self.data_root = data_root.absolute()
        self.checks = None if checking else self.data_root
        self.inputs_folder = inputs_folder
        self._pool = ThreadPoolExecutor(WORKERS, thread_name_prefix="gta-run")
        self._runs: dict[str, Future[Run]] = {}
        # Idempotency key -> (the request it was first used with, its run id).
        self._keys: dict[str, tuple[tuple[Any, ...], str]] = {}
        # Makes the idempotency check and the start one step for concurrent callers.
        self._lock = threading.Lock()

    def start(
        self,
        adapter: Adapter,
        run_type: str,
        inputs: dict[str, Any],
        derived_from: Sequence[str] = (),
        key: str | None = None,
    ) -> str:
        """The new run's id, or the first run's id for a reused idempotency key.

        Validating and staging the inputs is fast, so an MCP call can wait for it. Raises
        InputError or RunError, before any run folder exists, when the request is rejected.
        """
        name = adapter.manifest["name"]
        request = (name, run_type, inputs, list(derived_from))
        with self._lock:
            if key is not None and key in self._keys:
                first, run_id = self._keys[key]
                if first != request:
                    raise InputError(f"idempotency key {key} was used for a different request")
                return run_id
            spec = run_type_spec(adapter, run_type)
            for run_id in derived_from:
                runs.succeeded(run_id, self.data_root)
            schema = adapter.schemas[spec["input_schema"]]
            staged = stage_inputs(schema, inputs, self.data_root, self.inputs_folder)
            if adapter.manifest["runtime"]["kind"] == "docker":
                for file in staged.used:  # the container reads each copy at its /inputs path
                    staged.inputs[file["role"]] = container_path(file)
            folder, own_input = runs.create(self.data_root, staged.inputs)
            lineage = list(dict.fromkeys([*derived_from, *staged.derived_from]))
            used = [own_input, *staged.used]
            pending = Pending(adapter, spec, self.data_root, self.checks, folder, used, lineage)
            self._runs[pending.run_id] = self._pool.submit(_complete, pending)
            if key is not None:
                self._keys[key] = (request, pending.run_id)
            return pending.run_id

    def status(self, run_id: str) -> str:
        future = self._runs.get(run_id)
        if future is not None and not future.done():
            return "running" if future.running() else "queued"
        if future is not None and future.exception() is not None:
            return "failed"  # the hub itself failed; record() says why
        return self.record(run_id)["activity"]["status"]

    def record(self, run_id: str) -> dict[str, Any]:
        """A finished run's Evidence record, including runs from an earlier process."""
        future = self._runs.get(run_id)
        if future is None:
            return runs.record(run_id, self.data_root)
        if not future.done():
            raise InputError(f"run {run_id} has not finished; get_run_status shows its progress")
        return self._finished(run_id, future).evidence

    def wait(self, run_id: str) -> Run:
        """Block until a run started here finishes."""
        future = self._runs.get(run_id)
        if future is None:
            raise InputError(f"run {run_id} was not started by this hub")
        return self._finished(run_id, future)

    @staticmethod
    def _finished(run_id: str, future: Future[Run]) -> Run:
        exc = future.exception()  # waits for the run
        if exc is not None:
            raise RunError(f"the hub failed while running {run_id}: {exc}") from exc
        return future.result()
