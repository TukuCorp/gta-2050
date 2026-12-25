"""`doctor` on the echo fixture adapter, which declares the secret GTA_ECHO_TOKEN (spec/README.md).

Doctor says whether each declared secret is set and never prints its value, in any encoding.
"""

import asyncio
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from typer.testing import CliRunner

from hub import cli
from hub import doctor as doctor_mod
from hub.doctor import doctor
from hub.loader import Parts, discover_parts, load_adapter
from hub.server import build_server
from tests.conformance.conftest import DOCKER_IMAGE, copy_docker_echo
from tests.conformance.echo_runs import ENCODED, SECRET
from tests.mcp_calls import call

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TOKEN = "GTA_ECHO_TOKEN"


def find(report: dict[str, Any], name: str) -> dict[str, Any]:
    return next(check for check in report["checks"] if check["check"] == name)


def test_doctor_over_mcp_says_a_set_secret_is_set_and_never_shows_it(
    monkeypatch: pytest.MonkeyPatch, data_root: Path, inputs_folder: Path
) -> None:
    monkeypatch.setenv(TOKEN, SECRET)

    async def main() -> dict[str, Any]:
        async with Client(build_server(FIXTURES, data_root, inputs_folder)) as client:
            return await call(client, "doctor", {})

    report = asyncio.run(main())

    shown = json.dumps(report, ensure_ascii=False)
    assert [form for form in [*ENCODED, str(Path.home())] if form in shown] == []
    secret = find(report, f"echo secret {TOKEN}")
    assert secret["ok"] is True and "is set" in secret["detail"]
    assert find(report, "python")["ok"] is True
    assert "no adapter needs it" in find(report, "docker")["detail"]
    engine = find(report, "echo engine")
    assert engine["ok"] is True
    assert engine["detail"].startswith("echo 0 ")  # the engine name and its version
    assert "[redacted]" in engine["detail"]  # the echo version prints the secret on purpose
    assert report["ok"] is True and report["warnings"] == []
    assert all("fix" not in check for check in report["checks"])


def test_gta_doctor_warns_on_an_unset_secret_and_exits_zero(
    monkeypatch: pytest.MonkeyPatch, data_root: Path
) -> None:
    monkeypatch.delenv(TOKEN, raising=False)
    monkeypatch.setattr(cli, "discover_parts", lambda root: discover_parts(root, FIXTURES))  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]

    result = CliRunner().invoke(cli.app, ["doctor", "--data-root", str(data_root)])

    assert result.exit_code == 0, result.output
    assert f"warn  echo secret {TOKEN}" in result.output
    assert f"{TOKEN} is not set" in result.output
    assert "echo runs fail" in result.output  # it blocks only echo's runs, not the install (#83)
    assert f"fix: set {TOKEN}" in result.output


def test_doctor_flags_an_empty_secret_apart_from_a_missing_one(
    monkeypatch: pytest.MonkeyPatch, data_root: Path
) -> None:
    monkeypatch.setenv(TOKEN, "")

    parts = discover_parts(data_root, FIXTURES)
    report = doctor(parts.adapters, parts.stubs, data_root)

    secret = find(report, f"echo secret {TOKEN}")
    assert secret["ok"] is False
    assert "is empty" in secret["detail"]
    assert report["ok"] is True and report["warnings"] == [f"echo secret {TOKEN}"]


def test_doctor_warns_when_docker_is_missing_since_only_docker_adapters_need_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = copy_docker_echo(tmp_path / "echo")
    monkeypatch.setenv("PATH", str(tmp_path))  # no docker on it

    report = doctor({"echo": load_adapter(folder)}, [], tmp_path / "data")

    docker = find(report, "docker")
    assert docker["ok"] is False and docker.get("warning") is True
    assert "needed by echo" in docker["detail"]
    assert report["ok"] is True and "docker" in report["warnings"]
    assert [c for c in report["checks"] if c["check"].endswith(" image")] == []


def fake_docker(
    monkeypatch: pytest.MonkeyPatch, returncode: int = 0, exc: Exception | None = None
) -> list[list[str]]:
    """A docker on the PATH that answers `returncode` or raises `exc`. Returns the calls to it."""
    calls: list[list[str]] = []

    def which(name: str) -> str | None:
        return "/usr/bin/docker" if name == "docker" else None

    def run(argv: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        if exc is not None:
            raise exc
        return subprocess.CompletedProcess(argv, returncode, "", "")

    monkeypatch.setenv(TOKEN, SECRET)
    monkeypatch.setattr(doctor_mod.shutil, "which", which)
    monkeypatch.setattr(doctor_mod.subprocess, "run", run)
    return calls


def test_doctor_looks_once_for_a_local_image_two_adapters_share_and_never_pulls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    adapters = {n: load_adapter(copy_docker_echo(tmp_path / n)) for n in ("echo", "echo2")}
    calls = fake_docker(monkeypatch)

    report = doctor(adapters, [], tmp_path / "data")

    for image in (find(report, "echo image"), find(report, "echo2 image")):
        assert image["ok"] is True
        assert "warning" not in image
        assert DOCKER_IMAGE in image["detail"]
    assert calls == [["/usr/bin/docker", "image", "inspect", DOCKER_IMAGE]]
    assert report["ok"] is True and report["warnings"] == []


@pytest.mark.parametrize(
    "exc",
    [subprocess.TimeoutExpired(["docker"], 10), OSError("daemon unreachable")],
)
def test_doctor_warns_when_docker_image_inspect_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, exc: Exception
) -> None:
    folder = copy_docker_echo(tmp_path / "echo")
    fake_docker(monkeypatch, exc=exc)

    report = doctor({"echo": load_adapter(folder)}, [], tmp_path / "data")

    image = find(report, "echo image")
    assert image["ok"] is False and image.get("warning") is True
    assert report["ok"] is True and "echo image" in report["warnings"]


def test_gta_doctor_warns_on_missing_docker_image_and_exits_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    adapter = load_adapter(copy_docker_echo(tmp_path / "echo"))
    monkeypatch.setattr(cli, "discover_parts", lambda root: Parts({"echo": adapter}, {}, []))  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    fake_docker(monkeypatch, returncode=1)

    result = CliRunner().invoke(cli.app, ["doctor", "--data-root", str(tmp_path / "data")])

    assert result.exit_code == 0, result.output
    assert "warn  echo image:" in result.output
    assert f"fix: run `docker pull {DOCKER_IMAGE}`" in result.output


def test_doctor_names_an_adapter_that_did_not_load(tmp_path: Path) -> None:
    broken = tmp_path / "adapters" / "broken"
    broken.mkdir(parents=True)
    (broken / "adapter.yaml").write_text("name: [", encoding="utf-8")

    parts = discover_parts(tmp_path / "data", tmp_path / "adapters")
    report = doctor(parts.adapters, parts.stubs, tmp_path / "data")

    stub = find(report, "broken adapter")
    assert stub["ok"] is False
    assert "gta check" in stub["fix"]
