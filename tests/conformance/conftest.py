"""The echo fixture adapter, run for real by the conformance tests."""

import shutil
from pathlib import Path

import pytest
import yaml

from hub import loader
from hub.loader import Adapter, load_adapter

ECHO = Path(__file__).resolve().parent / "fixtures" / "echo"


DOCKER_IMAGE = "ghcr.io/example/echo@sha256:" + "0" * 64


def copy_echo(folder: Path) -> Path:
    shutil.copytree(ECHO, folder, ignore=shutil.ignore_patterns("__pycache__"))
    return folder


def copy_docker_echo(folder: Path) -> Path:
    """The echo adapter declared as a Docker adapter (the image is never pulled)."""
    copy_echo(folder)
    manifest = yaml.safe_load((folder / "adapter.yaml").read_text(encoding="utf-8"))
    manifest["runtime"] = {"kind": "docker", "image": DOCKER_IMAGE}
    (folder / "adapter.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
    return folder


def record_pass(data_root: Path, adapter: Adapter) -> None:
    """What `gta check` leaves behind when the adapter passes (ADR 0017)."""
    loader.record_pass(adapter, data_root, {"name": adapter.manifest["name"]})


@pytest.fixture(scope="session")
def echo() -> Adapter:
    return load_adapter(ECHO)


@pytest.fixture(scope="session")
def data_root(tmp_path_factory: pytest.TempPathFactory, echo: Adapter) -> Path:
    """Shared across tests so the echo environment is built once. Echo is a mod to the hub, so
    the root holds a conformance pass for it, as `gta check` would record (ADR 0017)."""
    root = tmp_path_factory.mktemp("gta-data")
    record_pass(root, echo)
    return root


@pytest.fixture
def inputs_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "my-inputs"
    folder.mkdir()
    (folder / "profile.csv").write_bytes(b"generation_kw\n1.0\n")
    return folder
