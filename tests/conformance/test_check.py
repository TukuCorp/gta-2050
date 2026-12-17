"""`gta check`: the conformance check a mod passes before the hub runs it (ADR 0017).

Each case builds a mod from the echo fixture with only the run types it needs, so the check
runs the real runner on real adapter processes.
"""

import json
from pathlib import Path
from typing import Any

import yaml
from typer.testing import CliRunner

from hub.cli import app
from hub.loader import load_adapter, refusal
from tests.conformance.conftest import copy_echo


def make_mod(tmp_path: Path, examples: dict[str, Any], run_types: list[str]) -> Path:
    folder = copy_echo(tmp_path / "echo-mod")
    manifest = yaml.safe_load((folder / "adapter.yaml").read_text(encoding="utf-8"))
    manifest["run_types"] = [rt for rt in manifest["run_types"] if rt["name"] in run_types]
    (folder / "adapter.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
    (folder / "examples").mkdir()
    (folder / "examples" / "recorded.json").write_text('{"recorded": true}', encoding="utf-8")
    for name, inputs in examples.items():
        path = folder / "examples" / f"{name}.input.json"
        path.write_text(json.dumps(inputs), encoding="utf-8")
    return folder


def gta_check(folder: Path, data_root: Path) -> tuple[int, str]:
    result = CliRunner().invoke(app, ["check", str(folder), "--data-root", str(data_root)])
    return result.exit_code, result.output


def test_a_mod_whose_examples_run_passes_and_the_pass_is_recorded(tmp_path: Path) -> None:
    # replay reads its gta-file input from examples/, as an earlier run's file would arrive.
    examples = {"echo": {}, "replay": {"file": "recorded.json"}}
    folder = make_mod(tmp_path, examples, ["echo", "replay"])
    data_root = tmp_path / "data"

    code, output = gta_check(folder, data_root)

    assert code == 0, output
    assert refusal(load_adapter(folder), data_root) is None
    [path] = (data_root / "checks").glob("*.json")
    record = json.loads(path.read_text(encoding="utf-8"))
    assert (record["name"], record["version"]) == ("echo", "0.1.0")
    assert "passed" in output


def check_fails(tmp_path: Path, folder: Path, *words: str) -> None:
    data_root = tmp_path / "data"
    code, output = gta_check(folder, data_root)
    assert code == 1, output
    for word in words:
        assert word in output
    assert not (data_root / "checks").exists()


def test_a_missing_example_fails_and_records_nothing(tmp_path: Path) -> None:
    folder = make_mod(tmp_path, {"echo": {}}, ["echo", "replay"])
    check_fails(tmp_path, folder, "replay", "examples/replay.input.json")


def test_a_failing_run_fails_and_records_nothing(tmp_path: Path) -> None:
    folder = make_mod(tmp_path, {"echo": {}, "fail": {}}, ["echo", "fail"])
    check_fails(tmp_path, folder, "fail")


def test_a_result_that_breaks_its_schema_fails_and_records_nothing(tmp_path: Path) -> None:
    folder = make_mod(tmp_path, {"mismatch": {}}, ["mismatch"])
    check_fails(tmp_path, folder, "mismatch")


def test_an_example_that_is_not_an_object_fails_and_records_nothing(tmp_path: Path) -> None:
    folder = make_mod(tmp_path, {"echo": [1, 2]}, ["echo"])
    check_fails(tmp_path, folder, "echo", "JSON object")


def test_an_unwritable_data_root_fails_with_the_reason(tmp_path: Path) -> None:
    folder = make_mod(tmp_path, {"echo": {}}, ["echo"])
    (tmp_path / "data").write_text("a file, not a folder", encoding="utf-8")
    code, output = gta_check(folder, tmp_path / "data")
    assert code == 1 and "could not be recorded" in output, output


def test_a_folder_that_does_not_load_fails_before_any_run(tmp_path: Path) -> None:
    folder = make_mod(tmp_path, {"echo": {}}, ["echo"])
    (folder / "adapter.yaml").write_text("name: [", encoding="utf-8")
    check_fails(tmp_path, folder, "adapter.yaml")
