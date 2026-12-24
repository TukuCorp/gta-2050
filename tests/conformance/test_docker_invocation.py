"""T12: the hub builds the outer `docker run` line itself, as `spec/README.md` fixes it.

These tests need no Docker: they pin the argv. A real container run lands with the image (#109).
"""

import json
import sys
from pathlib import Path

import pytest

from hub.loader import Adapter, load_adapter
from hub.runner import Runner, docker_argv
from hub.runs import RunError
from hub.staging import stage_inputs
from tests.conformance.conftest import DOCKER_IMAGE, copy_docker_echo, record_pass

FIXED = [
    "--rm",
    "--pull=never",
    "--network=none",
    "--read-only",
    "--tmpfs",
    "/tmp",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges",
]


@pytest.fixture
def docker_echo(tmp_path: Path, data_root: Path) -> Adapter:
    folder = copy_docker_echo(tmp_path / "echo")
    adapter = load_adapter(folder)
    record_pass(data_root, adapter)
    return adapter


def test_the_docker_line_is_fixed_and_ends_its_options_before_the_image(
    docker_echo: Adapter, data_root: Path, inputs_folder: Path, tmp_path: Path
) -> None:
    schema = docker_echo.schemas["schemas/echo.input.json"]
    staged = stage_inputs(schema, {"file": "profile.csv"}, data_root, inputs_folder)
    folder = tmp_path / "run_x"
    args = ["run", "--input", "input.json", "--out", "/run"]

    argv = docker_argv(docker_echo, folder, data_root, staged.used, ["GTA_ECHO_TOKEN"], args)

    end = argv.index("--")
    options = argv[2:end]
    assert argv[:2] == ["docker", "run"]
    assert options[: len(FIXED)] == FIXED
    user = options[options.index("--user") + 1]
    assert user != "0" and not user.startswith("0:") and not user.startswith("root")
    if sys.platform != "linux":
        assert user == "65534:65534"
    mounts = [options[i + 1] for i, flag in enumerate(options) if flag == "--mount"]
    digest = staged.used[0]["sha256"]
    copy = data_root / "inputs" / digest / "profile.csv"
    adapter_mount = f"type=bind,source={docker_echo.folder.resolve()},target=/adapter,readonly"
    assert mounts == [
        f"type=bind,source={folder},target=/run",
        adapter_mount,
        f"type=bind,source={copy},target=/inputs/{digest}/profile.csv,readonly",
    ]
    assert mounts.count(adapter_mount) == 1
    assert options == [
        *FIXED,
        "--user",
        user,
        "--workdir",
        "/run",
        "--name",
        "gta-run_x",  # what a timeout kills
        *[item for mount in mounts for item in ("--mount", mount)],
        "--env",
        "GTA_ECHO_TOKEN",  # the name, never the value
    ]
    assert argv[end + 1 :] == [DOCKER_IMAGE, *docker_echo.manifest["command"], *args]


def test_docker_rejects_an_adapter_folder_with_a_comma(tmp_path: Path, data_root: Path) -> None:
    folder = copy_docker_echo(tmp_path / "echo,comma")
    adapter = load_adapter(folder)

    with pytest.raises(RunError, match="comma"):
        docker_argv(adapter, tmp_path / "run_x", data_root, [], [], ["run"])


def test_a_docker_run_reads_its_inputs_at_container_paths(
    docker_echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    runner = Runner(data_root, inputs_folder)

    run = runner.wait(runner.start(docker_echo, "echo", {"file": "profile.csv"}))

    inputs = json.loads((run.folder / "input.json").read_text(encoding="utf-8"))
    digest = run.evidence["used"][1]["sha256"]
    assert inputs["file"] == f"/inputs/{digest}/profile.csv"
