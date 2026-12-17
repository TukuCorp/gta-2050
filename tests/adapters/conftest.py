import os
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def data_root(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One data root per session, so each adapter environment is built once."""
    if request.config.getoption("worker_sandbox"):
        pytest.skip("the worker sandbox has no network to build an adapter environment")
    return tmp_path_factory.mktemp("gta-data")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """`docker` tests need each image pulled first (the hub runs `--pull=never`), so they run
    only where GTA_REQUIRE_DOCKER=1 says so: CI's docker-adapters job."""
    if os.environ.get("GTA_REQUIRE_DOCKER") == "1":
        return
    skip = pytest.mark.skip(reason="needs the pinned image pulled; set GTA_REQUIRE_DOCKER=1")
    for item in items:
        if item.get_closest_marker("docker"):
            item.add_marker(skip)
