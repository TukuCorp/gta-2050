"""Opt-in `--worker-sandbox` flag so tmp_path works inside the Codex worker sandbox (issue #9)."""

import os
import re
from pathlib import Path

import pytest

_TEMPROOT = Path(__file__).resolve().parent.parent / ".tmp"


class _WorkerSandboxTmpPath:
    # The sandbox keeps %TEMP% outside the writable workspace, and Python on
    # Windows turns pytest's mkdir(mode=0o700) into an owner-only ACL that the
    # sandbox's restricted token cannot open, so build dirs in .tmp/ with the
    # default mode. The worktree is thrown away after review, so no cleanup.
    @pytest.fixture
    def tmp_path(self, request: pytest.FixtureRequest) -> Path:
        path = _TEMPROOT / str(os.getpid()) / re.sub(r"\W", "_", request.node.nodeid)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
        path.mkdir(parents=True)
        return path


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--worker-sandbox",
        action="store_true",
        help="build tmp_path under .tmp/ so it works inside the Codex worker sandbox",
    )


def pytest_configure(config: pytest.Config) -> None:
    if config.getoption("worker_sandbox"):
        config.pluginmanager.register(_WorkerSandboxTmpPath(), "worker-sandbox-tmp-path")
