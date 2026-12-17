"""The TRISK adapter chained from a real PACTA run in the pinned gta-r-engines image (CI).

The `docker` tests run only with GTA_REQUIRE_DOCKER=1, after the image is pulled (conftest).
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hub.loader import load_adapter, schema_error, spec_schema
from hub.runner import Run, Runner, docker_argv
from hub.staging import with_defaults

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "adapters" / "trisk"
PACTA = ROOT / "adapters" / "pacta"
INPUTS = ROOT / "tests" / "golden" / "pacta"  # one inputs folder for the whole chain
GOLDEN = ROOT / "tests" / "golden" / "trisk"
RUN_TYPE = "transition_stress"
INPUT = json.loads((ADAPTER / "schemas" / f"{RUN_TYPE}.input.json").read_text("utf-8"))
RESULT = GOLDEN / f"{RUN_TYPE}.result.json"

ENGINE_VERSION = load_adapter(ADAPTER).manifest["engine"]["version"]


def golden_inputs(pacta_result: str) -> dict[str, Any]:
    inputs = json.loads((GOLDEN / f"{RUN_TYPE}.input.json").read_text(encoding="utf-8"))
    return inputs | {"pacta_result": pacta_result}


def stress(runner: Runner, inputs: dict[str, Any]) -> Run:
    return runner.wait(runner.start(load_adapter(ADAPTER), RUN_TYPE, inputs))


@pytest.fixture(scope="module")
def pacta_run(data_root: Path) -> Run:
    runner = Runner(data_root, INPUTS)
    pacta_inputs = json.loads((INPUTS / "loanbook_alignment.input.json").read_text("utf-8"))
    run = runner.wait(runner.start(load_adapter(PACTA), "loanbook_alignment", pacta_inputs))
    assert run.evidence["activity"]["status"] == "succeeded", run.evidence["activity"].get("error")
    return run


def test_golden_inputs_match_the_input_schema() -> None:
    placeholder = f"run_{'0' * 32}/raw_result.json"
    assert schema_error(INPUT, with_defaults(INPUT, golden_inputs(placeholder))) is None


@pytest.mark.docker
def test_version_prints_the_engine_version(tmp_path: Path) -> None:
    argv = docker_argv(load_adapter(ADAPTER), tmp_path, tmp_path, [], [], ["version"])
    proc = subprocess.run(argv, capture_output=True, text=True, timeout=300)

    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout) == {"engine_version": ENGINE_VERSION}


@pytest.mark.docker
def test_the_pacta_chain_gives_the_golden_result_and_its_lineage(
    data_root: Path, pacta_run: Run
) -> None:
    pacta_id = pacta_run.evidence["evidence_id"]
    run = stress(Runner(data_root, INPUTS), golden_inputs(f"{pacta_id}/raw_result.json"))

    record = run.evidence
    assert record["activity"]["status"] == "succeeded", record["activity"].get("error")
    assert schema_error(spec_schema("evidence"), record) is None
    assert record["activity"]["engine"]["version"] == ENGINE_VERSION
    assert record["wasDerivedFrom"] == [pacta_id]
    assert f"runs/{pacta_id}/raw_result.json" in [used["path"] for used in record["used"]]
    result = record["entity"]["normalized_result"]
    shown = json.dumps(result, indent=2)
    if not RESULT.is_file():
        raw = json.loads((run.folder / record["entity"]["raw_result"]["path"]).read_text("utf-8"))
        loans = json.dumps(raw["loan_stress"])  # what an independent recompute needs
        pytest.fail(f"no golden result yet; this run gave:\n{shown}\nloans: {loans}")
    assert result == json.loads(RESULT.read_text("utf-8")), shown


@pytest.mark.docker
def test_an_unknown_scenario_is_a_failed_run_not_a_crash(data_root: Path, pacta_run: Run) -> None:
    inputs = golden_inputs(f"{pacta_run.evidence['evidence_id']}/raw_result.json")
    run = stress(Runner(data_root, INPUTS), inputs | {"target_scenario": "no_such_scenario"})

    activity = run.evidence["activity"]
    assert activity["status"] == "failed"
    assert "target_scenario no_such_scenario is not a target scenario" in activity["error"]


@pytest.mark.docker
def test_a_loan_without_a_company_id_is_a_failed_run(
    data_root: Path, pacta_run: Run, tmp_path: Path
) -> None:
    inputs_folder = shutil.copytree(INPUTS, tmp_path / "inputs")
    raw = json.loads((pacta_run.folder / "raw_result.json").read_text("utf-8"))
    raw["matched_loanbook"][0]["company_id"] = ""
    (inputs_folder / "raw_result.json").write_text(json.dumps(raw), encoding="utf-8")
    run = stress(Runner(data_root, inputs_folder), golden_inputs("raw_result.json"))

    activity = run.evidence["activity"]
    assert activity["status"] == "failed"
    assert "a matched loan has no company_id" in activity["error"]
