"""Engine environments outlive a test session, and two sessions never share a live root (#7)."""

from pathlib import Path

import pytest

from hub import runner
from hub.loader import BUILT_IN, load_adapter
from tests.adapters.conftest import shared_root


def test_a_second_session_finds_the_first_ones_environments_and_nothing_else(
    tmp_path: Path,
) -> None:
    with shared_root(tmp_path / "root") as root:
        assert root is not None
        for kept in ("envs/pysam/gta-env.json", "runs/run_1/evidence.json", "stray.txt"):
            (root / kept).parent.mkdir(parents=True, exist_ok=True)
            (root / kept).write_text("{}", encoding="utf-8")
        (root / "stray.txt").chmod(0o444)  # the hub stages input files read-only
        (root / "runs/run_1/evidence.json").chmod(0o444)

    with shared_root(tmp_path / "root") as root:
        assert root is not None
        assert (root / "envs/pysam/gta-env.json").is_file()
        assert [child.name for child in root.iterdir()] == ["envs"]


def test_a_session_gets_no_shared_root_while_another_holds_it(tmp_path: Path) -> None:
    with shared_root(tmp_path / "root") as first:
        assert first is not None
        (first / "runs").mkdir()
        with shared_root(tmp_path / "root") as second:
            assert second is None
        assert (first / "runs").is_dir()


def test_a_second_session_does_not_install_an_engine_again(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if request.config.getoption("worker_sandbox"):
        pytest.skip("the worker sandbox has no network to build an adapter environment")
    adapter = load_adapter(BUILT_IN / "reopt-api")
    with shared_root(tmp_path / "root") as root:
        assert root is not None
        built = runner.adapter_python(adapter, root)

    def no_install(argv: list[str]) -> str:
        raise AssertionError(f"built again: {argv}")

    monkeypatch.setattr(runner, "_child_stdout", no_install)
    with shared_root(tmp_path / "root") as root:
        assert root is not None
        assert runner.adapter_python(adapter, root) == built
