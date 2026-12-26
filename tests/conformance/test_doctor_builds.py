"""Doctor builds two engines at a time (#50): same report order, and Ctrl-C starts no more."""

import _thread
import threading
import time
from pathlib import Path

import pytest

from hub import doctor as doctor_mod
from hub.doctor import doctor
from hub.loader import Adapter, load_adapter
from hub.runs import RunError
from tests.conformance.conftest import copy_echo


def test_doctor_builds_engines_together_and_reports_them_in_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    adapters = {n: load_adapter(copy_echo(tmp_path / n)) for n in ("first", "second")}
    both_started = threading.Barrier(2)

    def build(adapter: Adapter, _data_root: Path) -> str:
        both_started.wait(timeout=10)
        if adapter.folder.name == "first":
            raise RunError("no wheel")
        return "1.0"

    monkeypatch.setattr(doctor_mod, "engine_version", build)
    report = doctor(adapters, [], tmp_path / "data")

    engines = [(c["ok"], c["detail"]) for c in report["checks"] if c["check"] == "echo engine"]
    assert engines == [(False, "no wheel"), (True, "echo 1.0")]
    assert report["ok"] is False


def test_ctrl_c_during_a_build_starts_no_other_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    adapters = {n: load_adapter(copy_echo(tmp_path / n)) for n in ("a", "b", "c", "d")}
    started: list[str] = []
    both = threading.Barrier(2)

    def build(adapter: Adapter, _data_root: Path) -> str:
        started.append(adapter.folder.name)
        if both.wait(timeout=10) == 0:
            time.sleep(0.05)  # lets doctor block first; an interrupt on its way there can hang it
            _thread.interrupt_main()
        both.wait(timeout=10)
        return "1.0"

    monkeypatch.setattr(doctor_mod, "engine_version", build)
    with pytest.raises(KeyboardInterrupt):
        doctor(adapters, [], tmp_path / "data")
    assert sorted(started) == ["a", "b"]
