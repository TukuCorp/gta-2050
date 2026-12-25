import os
import shutil
import stat
import sys
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO

import pytest

SHARED = Path(__file__).resolve().parents[2] / ".tmp" / "adapter-tests"


def _lock(file: IO[bytes]) -> bool:
    """Take the file's lock without waiting. The OS frees it when the file is closed."""
    try:
        if sys.platform == "win32":
            import msvcrt

            file.seek(0)  # Windows locks from the file position on
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _remove(path: Path) -> None:
    """Delete a file or a folder. The hub stages inputs read-only, which blocks deletion."""
    for file in [path, *path.rglob("*")]:
        if file.is_file():
            file.chmod(stat.S_IREAD | stat.S_IWRITE)
    shutil.rmtree(path) if path.is_dir() else path.unlink()


@contextmanager
def shared_root(root: Path) -> Generator[Path | None]:
    """A data root that keeps only its engine environments between sessions, or None while
    another session holds it. The hub itself rebuilds an environment that is out of date."""
    root.mkdir(parents=True, exist_ok=True)
    with open(root.with_suffix(".lock"), "ab") as file:
        if not _lock(file):
            yield None
            return
        for child in root.iterdir():
            if child.name != "envs":
                _remove(child)
        yield root


@pytest.fixture(scope="session")
def data_root(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[Path]:
    """One data root per session, so each adapter environment is built once."""
    if request.config.getoption("worker_sandbox"):
        pytest.skip("the worker sandbox has no network to build an adapter environment")
    if os.environ.get("CI"):  # a CI machine starts empty, so there is nothing to keep
        yield tmp_path_factory.mktemp("gta-data")
        return
    with shared_root(SHARED) as root:
        yield root or tmp_path_factory.mktemp("gta-data")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """`docker` tests need each image pulled first (the hub runs `--pull=never`), so they run
    only where GTA_REQUIRE_DOCKER=1 says so: CI's docker-adapters job."""
    if os.environ.get("GTA_REQUIRE_DOCKER") == "1":
        return
    skip = pytest.mark.skip(reason="needs the pinned image pulled; set GTA_REQUIRE_DOCKER=1")
    for item in items:
        if item.get_closest_marker("docker"):
            item.add_marker(skip)
