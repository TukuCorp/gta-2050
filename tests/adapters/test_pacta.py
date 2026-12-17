"""The PACTA adapter on the real engine in the pinned gta-r-engines image (CI: `docker-adapters`).

The `docker` tests run only with GTA_REQUIRE_DOCKER=1, after the image is pulled (conftest).
"""

import csv
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hub.doctor import doctor
from hub.loader import load_adapter, schema_error, spec_schema
from hub.runner import Runner, docker_argv
from hub.staging import with_defaults

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "adapters" / "pacta"
GOLDEN = ROOT / "tests" / "golden" / "pacta"
RUN_TYPE = "loanbook_alignment"
INPUT = json.loads((ADAPTER / "schemas" / f"{RUN_TYPE}.input.json").read_text("utf-8"))
RESULT = GOLDEN / f"{RUN_TYPE}.result.json"

ENGINE_VERSION = load_adapter(ADAPTER).manifest["engine"]["version"]


def golden_inputs() -> dict[str, Any]:
    return json.loads((GOLDEN / f"{RUN_TYPE}.input.json").read_text(encoding="utf-8"))


def _drop_tech(src: Path, dst: Path, sector: str, technology: str) -> None:
    with src.open("r", encoding="utf-8", newline="") as fin:
        reader = csv.DictReader(fin)
        assert reader.fieldnames is not None
        rows = [
            row
            for row in reader
            if not (row["sector"] == sector and row["technology"] == technology)
        ]
        with dst.open("w", encoding="utf-8", newline="") as fout:
            writer = csv.DictWriter(fout, fieldnames=reader.fieldnames)
            writer.writeheader()
            writer.writerows(rows)


def _one_sided_inputs(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("loanbook.csv", "region_isos.csv"):
        shutil.copyfile(GOLDEN / name, folder / name)
    _drop_tech(GOLDEN / "assets.csv", folder / "assets.csv", "power", "hydrocap")
    _drop_tech(GOLDEN / "scenario.csv", folder / "scenario.csv", "power", "gascap")
    return folder


def test_golden_inputs_match_the_input_schema() -> None:
    assert schema_error(INPUT, with_defaults(INPUT, golden_inputs())) is None


@pytest.mark.docker
def test_version_prints_the_engine_version(tmp_path: Path) -> None:
    argv = docker_argv(load_adapter(ADAPTER), tmp_path, tmp_path, [], [], ["version"])
    proc = subprocess.run(argv, capture_output=True, text=True, timeout=300)

    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout) == {"engine_version": ENGINE_VERSION}


@pytest.mark.docker
def test_the_synthetic_loan_book_gives_the_golden_result(data_root: Path) -> None:
    runner = Runner(data_root, GOLDEN)
    run = runner.wait(runner.start(load_adapter(ADAPTER), RUN_TYPE, golden_inputs()))

    record = run.evidence
    assert record["activity"]["status"] == "succeeded", record["activity"].get("error")
    assert schema_error(spec_schema("evidence"), record) is None
    assert record["activity"]["engine"]["version"] == ENGINE_VERSION
    result = record["entity"]["normalized_result"]
    shown = json.dumps(result, indent=2)
    assert RESULT.is_file(), f"no golden result yet; this run gave:\n{shown}"
    assert result == json.loads(RESULT.read_text("utf-8")), shown  # one pinned image, one answer
    raw = json.loads((run.folder / record["entity"]["raw_result"]["path"]).read_text("utf-8"))
    loans = raw["matched_loanbook"]
    assert len(loans) == result["matched_loans"]
    assert all(loan["company_id"] for loan in loans)  # what TRISK (#112) joins on


@pytest.mark.docker
def test_an_unknown_scenario_is_a_failed_run_not_a_crash(data_root: Path) -> None:
    runner = Runner(data_root, GOLDEN)
    inputs = golden_inputs() | {"target_scenario": "no_such_scenario"}
    run = runner.wait(runner.start(load_adapter(ADAPTER), RUN_TYPE, inputs))

    activity = run.evidence["activity"]
    assert activity["status"] == "failed"
    assert "no_such_scenario is not in the scenario file" in activity["error"]


def test_one_sided_inputs_drop_one_tech_from_each_side(tmp_path: Path) -> None:
    folder = _one_sided_inputs(tmp_path)

    assets = (folder / "assets.csv").read_text(encoding="utf-8")
    scenario = (folder / "scenario.csv").read_text(encoding="utf-8")
    assert ",power,hydrocap," not in assets
    assert ",power,hydrocap," in scenario
    assert ",power,gascap," in assets
    assert ",power,gascap," not in scenario
    assert schema_error(INPUT, with_defaults(INPUT, golden_inputs())) is None


@pytest.mark.docker
def test_one_sided_technologies_zero_missing_projected_and_warn_on_missing_target(
    data_root: Path, tmp_path: Path
) -> None:
    folder = _one_sided_inputs(tmp_path)
    runner = Runner(data_root, folder)
    run = runner.wait(runner.start(load_adapter(ADAPTER), RUN_TYPE, golden_inputs()))

    record = run.evidence
    assert record["activity"]["status"] == "succeeded", record["activity"].get("error")
    assert schema_error(spec_schema("evidence"), record) is None
    by_tech = {
        (row["sector"], row["technology"]): row
        for row in record["entity"]["normalized_result"]["technologies"]
    }
    hydro = by_tech[("power", "hydrocap")]
    assert hydro["projected_share"] == 0
    assert hydro["target_share"] > 0
    assert hydro["aligned"] is False
    assert ("power", "gascap") not in by_tech
    expected_warning = (
        "power gascap left out: no synthetic_transition target share "
        "or no increasing/decreasing direction in r2dii.data"
    )
    assert expected_warning in record["warnings"]


@pytest.mark.docker
def test_zero_outstanding_loan_does_not_warn_on_missing_target(
    data_root: Path, tmp_path: Path
) -> None:
    folder = _one_sided_inputs(tmp_path)
    with (folder / "assets.csv").open("r", encoding="utf-8", newline="") as fin:
        gascap_companies = {
            row["name_company"].strip().lower()
            for row in csv.DictReader(fin)
            if row["sector"] == "power" and row["technology"] == "gascap"
        }
    with (folder / "loanbook.csv").open("r", encoding="utf-8", newline="") as fin:
        reader = csv.DictReader(fin)
        assert reader.fieldnames is not None
        rows = list(reader)
        for row in rows:
            if row["name_direct_loantaker"].strip().lower() in gascap_companies:
                row["loan_size_outstanding"] = "0"
        with (folder / "loanbook.csv").open("w", encoding="utf-8", newline="") as fout:
            writer = csv.DictWriter(fout, fieldnames=reader.fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    runner = Runner(data_root, folder)
    run = runner.wait(runner.start(load_adapter(ADAPTER), RUN_TYPE, golden_inputs()))

    record = run.evidence
    assert record["activity"]["status"] == "succeeded", record["activity"].get("error")
    assert all("power gascap left out:" not in w for w in record["warnings"])


@pytest.mark.docker
def test_doctor_reports_pulled_pacta_image_ok(data_root: Path) -> None:
    report = doctor({"pacta": load_adapter(ADAPTER)}, [], data_root)

    image = next(check for check in report["checks"] if check["check"] == "pacta image")
    assert image["ok"] is True
    assert "warning" not in image
    assert report["ok"] is True
