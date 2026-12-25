"""The PySAM adapter on the real engine, in an environment built from its own lock file."""

import asyncio
import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from typer.testing import CliRunner

from hub.cli import app
from hub.loader import load_adapter, schema_error, spec_schema
from hub.runner import Runner, adapter_python
from hub.server import build_server
from hub.staging import with_defaults
from tests.conformance.conftest import record_pass
from tests.mcp_calls import call, finished

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "adapters" / "pysam"
GOLDEN = ROOT / "tests" / "golden" / "pysam"
PROFILE = GOLDEN / "pv_generation_8760_kw.csv"
RUN_OUTPUT = spec_schema("run-output")
INPUT = json.loads((ADAPTER / "schemas" / "ppa_single_owner.input.json").read_text("utf-8"))
RESULT = json.loads((ADAPTER / "schemas" / "ppa_single_owner.result.json").read_text("utf-8"))
# The golden file comes from the Windows wheel; the price solver iterates in compiled code,
# so other platforms may differ in the last digits.
SOLVER_TOLERANCE = 1e-4


@pytest.fixture(scope="session")
def engine_python(data_root: Path) -> Path:
    """The environment the hub builds: only the adapter's lock, the adapter folder on its path."""
    return adapter_python(load_adapter(ADAPTER), data_root)


def golden_inputs() -> dict[str, Any]:
    golden = json.loads((GOLDEN / "ppa_single_owner.input.json").read_text(encoding="utf-8"))
    inputs = with_defaults(INPUT, golden)  # as the hub stages them
    inputs["generation_profile"] = str(PROFILE)  # the hub passes the staged copy's full path
    return inputs


def run_adapter(python: Path, folder: Path, inputs: dict[str, Any]) -> dict[str, Any]:
    folder.mkdir()
    (folder / "input.json").write_text(json.dumps(inputs), encoding="utf-8")
    args = ["run", "--run-type", "ppa_single_owner", "--input", "input.json", "--out", str(folder)]
    proc = subprocess.run(
        [str(python), "-I", "-m", "gta_pysam", *args],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert proc.returncode == 0, proc.stderr
    output: dict[str, Any] = json.loads(proc.stdout)
    assert schema_error(RUN_OUTPUT, output) is None
    return output


def expected_result() -> dict[str, Any]:
    return json.loads((GOLDEN / "ppa_single_owner.result.json").read_text(encoding="utf-8"))


def test_the_adapter_passes_the_hub_load_gate() -> None:
    adapter = load_adapter(ADAPTER)

    assert adapter.manifest["name"] == "pysam"


def test_golden_inputs_match_the_input_schema() -> None:
    assert schema_error(INPUT, golden_inputs()) is None


def test_profile_file_run_matches_the_golden_result(engine_python: Path, tmp_path: Path) -> None:
    run = tmp_path / "run"

    output = run_adapter(engine_python, run, golden_inputs())

    assert output["status"] == "succeeded"
    assert output["engine_version"] == "8.0.0"
    assert output["normalized_result"] == pytest.approx(expected_result(), rel=SOLVER_TOLERANCE)  # pyright: ignore[reportUnknownMemberType]
    assert schema_error(RESULT, output["normalized_result"]) is None
    raw = run / output["raw_result"]["path"]
    assert hashlib.sha256(raw.read_bytes()).hexdigest() == output["raw_result"]["sha256"]


def test_a_hub_run_writes_evidence_in_its_run_folder(data_root: Path) -> None:
    inputs = json.loads((GOLDEN / "ppa_single_owner.input.json").read_text(encoding="utf-8"))
    adapter = load_adapter(ADAPTER)

    runner = Runner(data_root, GOLDEN)
    run = runner.wait(runner.start(adapter, "ppa_single_owner", inputs))

    record = run.evidence
    assert record["activity"]["status"] == "succeeded", record["activity"].get("error")
    assert schema_error(spec_schema("evidence"), record) is None
    result = record["entity"]["normalized_result"]
    assert result == pytest.approx(expected_result(), rel=SOLVER_TOLERANCE)  # pyright: ignore[reportUnknownMemberType]
    assert record["activity"]["adapter"]["origin"] == "built-in"
    assert record["activity"]["engine"] == {"name": "PySAM (NLR-PySAM)", "version": "8.0.0"}
    assert record["methodology"] == adapter.manifest["methodology"]
    assert {p.name for p in run.folder.iterdir()} == {
        "input.json",
        "raw_result.json",
        "evidence.json",
    }
    digest = hashlib.sha256(PROFILE.read_bytes()).hexdigest()
    assert [u["path"] for u in record["used"]] == [
        f"runs/{run.folder.name}/input.json",
        f"inputs/{digest}/{PROFILE.name}",
    ]


def test_an_mcp_client_drives_the_run(data_root: Path) -> None:
    inputs = json.loads((GOLDEN / "ppa_single_owner.input.json").read_text(encoding="utf-8"))
    request = {"adapter": "pysam", "run_type": "ppa_single_owner", "inputs": inputs}

    async def main() -> dict[str, Any]:
        async with Client(build_server(ROOT / "adapters", data_root, GOLDEN)) as client:
            started = await call(client, "start_run", request)
            status = await finished(client, started["run_id"])
            assert status["status"] == "succeeded", status
            report = {"run_ids": [started["run_id"]], "title": "PPA price", "answer": "See below."}
            written = await call(client, "render_report", report)
            path = Path(written["path"])
            assert path.parent == data_root / "reports"
            assert started["run_id"] in path.read_text(encoding="utf-8")
            crate = (Path(written["crate"]) / "ro-crate-metadata.json").read_text(encoding="utf-8")
            assert f'"#{started["run_id"]}"' in crate
            return await call(client, "get_run_result", {"run_id": started["run_id"]})

    evidence = asyncio.run(main())

    assert schema_error(spec_schema("evidence"), evidence) is None
    result = evidence["entity"]["normalized_result"]
    assert result == pytest.approx(expected_result(), rel=SOLVER_TOLERANCE)  # pyright: ignore[reportUnknownMemberType]


def test_generation_series_gives_the_same_result_as_the_file(
    engine_python: Path, tmp_path: Path
) -> None:
    inputs = golden_inputs()
    del inputs["generation_profile"]
    inputs["generation_kw"] = read_profile(PROFILE)

    output = run_adapter(engine_python, tmp_path / "run", inputs)

    assert output["normalized_result"] == pytest.approx(expected_result(), rel=SOLVER_TOLERANCE)  # pyright: ignore[reportUnknownMemberType]


def test_a_short_profile_is_a_failed_run_not_a_crash(engine_python: Path, tmp_path: Path) -> None:
    short = tmp_path / "short.csv"
    short.write_text("generation_kw\n" + "1.0\n" * 100, encoding="utf-8")
    inputs = golden_inputs() | {"generation_profile": str(short)}

    output = run_adapter(engine_python, tmp_path / "run", inputs)

    assert output["status"] == "failed"
    assert "8760" in output["error"]["message"]


@pytest.mark.parametrize(
    ("text", "pointer"),
    [("generation_kw\n" + "1.0\n" * 100, {}), ("[1.0]", {"generation_pointer": ""})],
    ids=["csv", "json"],
)
def test_a_profile_with_a_byte_order_mark_is_read(
    engine_python: Path, tmp_path: Path, text: str, pointer: dict[str, str]
) -> None:
    short = tmp_path / "short"
    short.write_text(text, encoding="utf-8-sig")  # as Excel's CSV UTF-8 and some editors save it
    inputs = golden_inputs() | pointer | {"generation_profile": str(short)}

    output = run_adapter(engine_python, tmp_path / "run", inputs)

    assert "8760" in output["error"]["message"]


def test_version_prints_the_engine_version(engine_python: Path) -> None:
    proc = subprocess.run(
        [str(engine_python), "-I", "-m", "gta_pysam", "version"],
        check=True,
        capture_output=True,
        text=True,
    )

    assert json.loads(proc.stdout) == {"engine_version": "8.0.0"}


def test_gta_doctor_passes_for_pysam_without_the_reopt_key(
    engine_python: Path, data_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("NLR_DEVELOPER_API_KEY", raising=False)  # #83
    result = CliRunner().invoke(app, ["doctor", "--data-root", str(data_root)])

    assert result.exit_code == 0, result.output
    assert "ok    pysam engine: PySAM (NLR-PySAM) 8.0.0" in result.output
    assert "warn  reopt-api secret NLR_DEVELOPER_API_KEY" in result.output


def test_profile_script_reproduces_the_checked_in_profile(tmp_path: Path) -> None:
    out = tmp_path / "profile.csv"

    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "synthetic_pv_profile.py"), str(out)], check=True
    )

    # libm may differ by an ulp across platforms, which can flip a value's third decimal.
    assert read_profile(out) == pytest.approx(read_profile(PROFILE), abs=0.0011)  # pyright: ignore[reportUnknownMemberType]


def read_profile(path: Path) -> list[float]:
    with path.open(encoding="utf-8", newline="") as f:
        return [float(row["generation_kw"]) for row in csv.DictReader(f)]


REOPT_GOLDEN = ROOT / "tests" / "golden" / "reopt-api"
ECHO = ROOT / "tests" / "conformance" / "fixtures" / "echo"
REOPT_PV = json.loads((REOPT_GOLDEN / "response.json").read_text(encoding="utf-8"))["outputs"]["PV"]
PV_COST_PER_KW = 1400


def from_reopt(run_id: str) -> dict[str, Any]:
    """The PPA playbook's hand-off: REopt's PV size and per-kW production into PySAM."""
    return {
        "system_capacity_kw": REOPT_PV["size_kw"],
        "generation_profile": f"{run_id}/raw_result.json",
        "generation_pointer": "/outputs/PV/production_factor_series",
        "generation_per_kw": True,
        "installed_cost": REOPT_PV["size_kw"] * PV_COST_PER_KW,
        "ppa_price_per_kwh": 0.1036,
        "target_irr": 0.08,
    }


def test_generation_from_an_earlier_reopt_run_prices_the_offer(data_root: Path) -> None:
    runner = Runner(data_root, REOPT_GOLDEN)
    echo = load_adapter(ECHO)
    record_pass(data_root, echo)  # echo is a mod to the hub (ADR 0017)
    # The recorded REopt response, staged as an earlier run's raw result without network.
    reopt = runner.wait(runner.start(echo, "replay", {"file": "response.json"}))
    reopt_id = reopt.evidence["evidence_id"]

    run = runner.wait(runner.start(load_adapter(ADAPTER), "ppa_single_owner", from_reopt(reopt_id)))

    record = run.evidence
    assert record["activity"]["status"] == "succeeded", record["activity"].get("error")
    assert record["wasDerivedFrom"] == [reopt_id]
    assert f"runs/{reopt_id}/raw_result.json" in [u["path"] for u in record["used"]]
    year_one = record["entity"]["normalized_result"]["annual_generation_kwh"]
    assert year_one == pytest.approx(REOPT_PV["year_one_energy_produced_kwh"], rel=1e-3)  # pyright: ignore[reportUnknownMemberType]


@pytest.mark.parametrize(
    ("pointer", "document", "reason"),
    [
        ("/outputs/missing", {"outputs": {}}, "/outputs/missing"),
        ("/outputs", {"outputs": {"PV": 1}}, "array of numbers"),
        ("/series", {"series": [1.0] * 10}, "8760"),
        ("/series/01", {"series": [[1.0] * 8760] * 2}, "names nothing"),
    ],
)
def test_a_pointer_that_gives_no_8760_hour_series_is_a_failed_run(
    engine_python: Path, tmp_path: Path, pointer: str, document: dict[str, Any], reason: str
) -> None:
    raw = tmp_path / "raw_result.json"
    raw.write_text(json.dumps(document), encoding="utf-8")
    inputs = golden_inputs() | {"generation_profile": str(raw), "generation_pointer": pointer}

    output = run_adapter(engine_python, tmp_path / "run", inputs)

    assert output["status"] == "failed"
    assert reason in output["error"]["message"]


def test_the_schema_takes_a_pointer_only_into_a_profile_file() -> None:
    series = golden_inputs()
    del series["generation_profile"]
    series["generation_kw"] = [1.0] * 8760

    assert schema_error(INPUT, golden_inputs() | {"generation_pointer": "/a~1b/0"}) is None
    assert schema_error(INPUT, golden_inputs() | {"generation_pointer": "outputs/PV"})
    assert schema_error(INPUT, series | {"generation_pointer": "/series"})
