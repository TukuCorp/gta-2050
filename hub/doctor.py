"""`gta doctor`: whether everything a run needs is in place, with a fix for each problem.

It says whether each declared secret is set, never its value (spec/README.md).
"""

import os
import shutil
import subprocess
import sys
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any

from hub import evidence
from hub.loader import Adapter
from hub.runner import engine_version
from hub.runs import RunError

MIN_PYTHON = (3, 11)
DOCKER_INSPECT_TIMEOUT = 15
# On 4 cores two builds halve the first run; a third saves nothing more (#50).
BUILDS = 2


def _check(name: str, ok: bool, detail: str, fix: str, warning: bool = False) -> dict[str, Any]:
    failed = {"fix": fix} | ({"warning": True} if warning else {})
    return {"check": name, "ok": ok, "detail": detail} | ({} if ok else failed)


def _python() -> dict[str, Any]:
    found = ".".join(map(str, sys.version_info[:3]))
    wanted = ".".join(map(str, MIN_PYTHON))
    ok = sys.version_info >= MIN_PYTHON
    return _check("python", ok, f"Python {found}", f"install Python {wanted} or later")


def _docker(adapters: dict[str, Adapter], docker_bin: str | None) -> dict[str, Any]:
    needed = [n for n, a in adapters.items() if a.manifest["runtime"]["kind"] == "docker"]
    if not needed:
        return _check("docker", True, "no adapter needs it", "")
    found = docker_bin is not None
    detail = f"{'found' if found else 'not found'}; needed by {', '.join(needed)}"
    # Docker blocks only the adapters that need it, not the install, so it warns like a secret.
    return _check("docker", found, detail, "install Docker and put `docker` on the PATH", True)


def _inspect_image(docker_bin: str, image: str) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            [docker_bin, "image", "inspect", image],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=DOCKER_INSPECT_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"could not inspect {image}: {evidence.without_home(str(exc))}"
    if proc.returncode == 0:
        return True, f"{image} present locally"
    return False, f"{image} not present locally, or the Docker daemon is not reachable"


def _docker_image(
    name: str, adapter: Adapter, docker_bin: str, cache: dict[str, tuple[bool, str]]
) -> dict[str, Any]:
    image = str(adapter.manifest["runtime"]["image"])
    if image not in cache:
        cache[image] = _inspect_image(docker_bin, image)
    ok, detail = cache[image]
    return _check(f"{name} image", ok, detail, f"run `docker pull {image}`", warning=True)


def _engine(adapter: Adapter, data_root: Path) -> dict[str, Any]:
    name = adapter.manifest["name"]
    engine = adapter.manifest["engine"]["name"]
    try:
        detail, ok = f"{engine} {engine_version(adapter, data_root)}", True
    except RunError as exc:
        detail, ok = str(exc), False
    fix = (
        "check the network, and that the adapter's lock pins wheels for this platform and "
        f"Python {sys.version_info.major}.{sys.version_info.minor}; then run `gta doctor` again"
    )
    return _check(f"{name} engine", ok, detail, fix)


def _secret(adapter: str, secret: dict[str, str]) -> dict[str, Any]:
    env = secret["env"]
    value = os.environ.get(env)
    state = "not set" if value is None else "empty" if not value else "set"
    ok = state == "set"
    detail = f"{env} is {state}: {secret['purpose']}"
    if not ok:
        detail += f"; {adapter} runs fail until it is set"
    fix = f"set {env} in the `env` of the gta server in your MCP client's config"
    # Assumes a secret is needed only by runs, not the build or `version` (those fail on
    # their own), so a missing key blocks one adapter, not the install, and warns (#83).
    return _check(f"{adapter} secret {env}", ok, detail, fix, warning=True)


def doctor(
    adapters: dict[str, Adapter], stubs: list[dict[str, str]], data_root: Path
) -> dict[str, Any]:
    """`ok` and every check; building each adapter's environment here surfaces a missing wheel
    early."""
    docker_bin = shutil.which("docker")
    checks = [_python(), _docker(adapters, docker_bin)]
    built: dict[str, Future[dict[str, Any]]] = {}
    with ThreadPoolExecutor(BUILDS) as pool:
        for name, adapter in adapters.items():
            if adapter.manifest["runtime"]["kind"] != "docker":
                # Never queue a build: Ctrl-C ends the running ones, and a queued one would start.
                if len(running := [f for f in built.values() if not f.done()]) == BUILDS:
                    wait(running, return_when=FIRST_COMPLETED)
                built[name] = pool.submit(_engine, adapter, data_root)
    inspected: dict[str, tuple[bool, str]] = {}
    for name, adapter in adapters.items():
        if adapter.manifest["runtime"]["kind"] == "docker":
            if docker_bin is not None:
                checks.append(_docker_image(name, adapter, docker_bin, inspected))
        else:
            checks.append(built[name].result())
        checks += [_secret(name, secret) for secret in adapter.manifest.get("secrets", [])]
    fix = "fix the folder, then run `gta check` on it"
    checks += [
        _check(f"{s['name']} {s['kind']}", False, evidence.without_home(s["reason"]), fix)
        for s in stubs
    ]
    warnings = [c["check"] for c in checks if c.get("warning")]
    ok = all(c["ok"] or c.get("warning") for c in checks)
    return {"ok": ok, "warnings": warnings, "checks": checks}
