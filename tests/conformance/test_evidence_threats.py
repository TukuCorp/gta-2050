"""Conformance tests for Evidence: threat model T4, T5, T8 and T14 (docs/security)."""

import json
from pathlib import Path
from typing import Any

import pytest

from hub.loader import Adapter, schema_error, spec_schema
from hub.runs import InputError
from tests.conformance.echo_runs import ENCODED, SECRET, error, result, run_echo, status


@pytest.fixture(autouse=True)
def secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GTA_ECHO_TOKEN", SECRET)


def assert_no_secret(text: str) -> None:
    for form in ENCODED:
        assert form not in text


def test_error_redaction(echo: Adapter, data_root: Path, inputs_folder: Path) -> None:
    crashed = run_echo(echo, data_root, inputs_folder, {}, run_type="crash")
    failed = run_echo(echo, data_root, inputs_folder, {}, run_type="fail")

    for run in (crashed, failed):
        text = error(run)
        assert status(run) == "failed"
        assert_no_secret(text)
        assert str(Path.home()) not in text
        assert "home=~" in text
        assert len(text) <= 4000
        assert_no_secret((run.folder / "evidence.json").read_text(encoding="utf-8"))
    assert "crashed on purpose" in error(crashed)


def test_no_secret_in_outputs(echo: Adapter, data_root: Path, inputs_folder: Path) -> None:
    run = run_echo(echo, data_root, inputs_folder, {})

    assert result(run)["env"]["GTA_ECHO_TOKEN"] == "[redacted]"
    assert_no_secret(json.dumps(run.evidence))
    assert_no_secret((run.folder / "evidence.json").read_text(encoding="utf-8"))


def test_no_token_passthrough(
    echo: Adapter, data_root: Path, inputs_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tokens = {
        "GITHUB_TOKEN": "ghp-client-token",
        "ANTHROPIC_API_KEY": "client-api-key",
        "MCP_AUTH_TOKEN": "client-bearer",
        "NREL_API_KEY": "undeclared-engine-key",
    }
    for name, value in tokens.items():
        monkeypatch.setenv(name, value)

    run = run_echo(echo, data_root, inputs_folder, {})

    seen = json.dumps(result(run))
    for name, value in tokens.items():
        assert name not in seen
        assert value not in seen


def test_evidence_cross_checks(echo: Adapter, data_root: Path, inputs_folder: Path) -> None:
    first = run_echo(echo, data_root, inputs_folder, {})
    first_id = first.evidence["evidence_id"]
    second = run_echo(echo, data_root, inputs_folder, {"file": f"{first_id}/raw_result.json"})

    record = second.evidence
    assert schema_error(spec_schema("evidence"), record) is None
    assert json.loads((second.folder / "evidence.json").read_text(encoding="utf-8")) == record
    assert record["evidence_id"] == record["activity"]["run_id"] == second.folder.name
    assert record["evidence_id"] not in record["wasDerivedFrom"]
    assert record["wasDerivedFrom"] == [first_id]
    assert record["activity"]["started_at"] <= record["activity"]["ended_at"]
    assert record["activity"]["adapter"]["content_hash"] == echo.content_hash
    # Only built-in adapters ship in adapters/; the echo fixture counts as a mod.
    assert record["activity"]["adapter"]["origin"] == "mod"
    assert record["used"][0]["path"] == f"runs/{record['evidence_id']}/input.json"
    assert "Test fixture only" in record["limitations_note"]


def test_input_json_holds_the_schema_defaults_the_adapter_runs_with(
    echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    defaulted = run_echo(echo, data_root, inputs_folder, {"text": "hi"})
    given = run_echo(echo, data_root, inputs_folder, {"text": "hi", "greeting": "hey"})

    def read(run: Any) -> dict[str, Any]:
        return json.loads((run.folder / "input.json").read_text(encoding="utf-8"))

    assert read(defaulted) == {"text": "hi", "greeting": "hello"}
    assert read(given) == {"text": "hi", "greeting": "hey"}


def test_lineage_must_be_a_succeeded_run_with_unchanged_files(
    echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    failed = run_echo(echo, data_root, inputs_folder, {}, run_type="fail")
    changed = run_echo(echo, data_root, inputs_folder, {})
    changed_id = changed.evidence["evidence_id"]
    (changed.folder / "raw_result.json").write_bytes(b'{"edited": true}')
    unfinished = data_root / "runs" / f"run_{'a' * 32}"
    unfinished.mkdir(parents=True)

    for derived_from in (failed.evidence["evidence_id"], unfinished.name):
        with pytest.raises(InputError):
            run_echo(echo, data_root, inputs_folder, {}, derived_from=(derived_from,))
    for file in ("raw_result.json", "input.json"):
        with pytest.raises(InputError):
            run_echo(echo, data_root, inputs_folder, {"file": f"{changed_id}/{file}"})


@pytest.mark.parametrize("run_type", ["mismatch", "bad_hash"])
def test_result_matches_result_schema(
    echo: Adapter, data_root: Path, inputs_folder: Path, run_type: str
) -> None:
    run = run_echo(echo, data_root, inputs_folder, {}, run_type=run_type)

    assert status(run) == "failed"
    assert "result" in error(run)
    assert run.evidence["entity"] == {}
    assert schema_error(spec_schema("evidence"), run.evidence) is None


def test_a_short_secret_never_corrupts_the_hub_fields(
    echo: Adapter, data_root: Path, inputs_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GTA_ECHO_TOKEN", "0")

    run = run_echo(echo, data_root, inputs_folder, {})

    assert status(run) == "succeeded", error(run)
    assert run.evidence["evidence_id"] == run.folder.name
    assert run.evidence["activity"]["adapter"]["content_hash"] == echo.content_hash


def test_a_raw_result_carrying_a_secret_fails_the_run(
    echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    run = run_echo(echo, data_root, inputs_folder, {}, run_type="raw_leak")

    assert status(run) == "failed"
    assert "secret" in error(run)
    assert run.evidence["entity"] == {}


def test_an_earlier_run_file_is_passed_as_a_staged_copy(
    echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    first = run_echo(echo, data_root, inputs_folder, {})
    first_id = first.evidence["evidence_id"]

    second = run_echo(echo, data_root, inputs_folder, {"file": f"{first_id}/raw_result.json"})

    passed = Path(result(second)["inputs"]["file"])
    assert passed.is_relative_to(data_root / "inputs")
    assert second.evidence["used"][1]["path"] == f"runs/{first_id}/raw_result.json"
