"""The OpenDSS hosting-capacity adapter on the real engine, in an environment built from its
own lock file, and the design review's S7 guard: bundled feeders only, shell commands off."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hub.loader import load_adapter, schema_error, spec_schema
from hub.runner import Runner, adapter_python
from hub.staging import with_defaults

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "adapters" / "opendss-hca"
GOLDEN = ROOT / "tests" / "golden" / "opendss-hca"
INPUT = json.loads((ADAPTER / "schemas" / "node_hosting_capacity.input.json").read_text("utf-8"))
RESULT = json.loads((ADAPTER / "schemas" / "node_hosting_capacity.result.json").read_text("utf-8"))


@pytest.fixture(scope="session")
def engine_python(data_root: Path) -> Path:
    return adapter_python(load_adapter(ADAPTER), data_root)


def golden_inputs() -> dict[str, Any]:
    return json.loads((GOLDEN / "node_hosting_capacity.input.json").read_text(encoding="utf-8"))


def test_the_adapter_passes_the_hub_load_gate() -> None:
    assert load_adapter(ADAPTER).manifest["name"] == "opendss-hca"


@pytest.mark.parametrize("case", ["node_hosting_capacity", "half_peak"])
def test_golden_files_match_their_schemas(case: str) -> None:
    inputs = json.loads((GOLDEN / f"{case}.input.json").read_text(encoding="utf-8"))
    expected = json.loads((GOLDEN / f"{case}.result.json").read_text("utf-8"))
    assert schema_error(INPUT, with_defaults(INPUT, inputs)) is None
    assert schema_error(RESULT, expected) is None


def test_only_bundled_feeders_can_be_named() -> None:
    feeders = {p.stem for p in (ADAPTER / "feeders").glob("*.dss")}
    assert set(INPUT["properties"]["feeder"]["enum"]) == feeders
    for name in ("../../../evil", "C:/feeders/x", "synthetic_25bus.dss"):
        assert schema_error(INPUT, {"feeder": name}) is not None


def test_the_engine_refuses_shell_commands(engine_python: Path) -> None:
    probe = (
        "from gta_opendss_hca import hca\n"
        "hca.open_feeder('synthetic_25bus')\n"
        "assert not hca.ENGINE.AllowDOScmd and not hca.ENGINE.AllowForms\n"
        "try:\n"
        "    hca.ENGINE.Text.Command = 'DOScmd echo reached'\n"
        "except Exception as exc:\n"
        "    print('refused', exc)\n"
    )
    proc = subprocess.run(
        [str(engine_python), "-I", "-c", probe],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.startswith("refused") and "DOScmd is disabled" in proc.stdout


def test_the_last_step_tests_max_kw_itself(engine_python: Path) -> None:
    probe = (
        "from gta_opendss_hca import hca\n"
        "print([hca._size(hca._steps(x), x) for x in"
        " ({'max_kw': 5075, 'step_kw': 50}, {'max_kw': 5000, 'step_kw': 50})])\n"
    )
    proc = subprocess.run(
        [str(engine_python), "-I", "-c", probe], capture_output=True, text=True, timeout=120
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "[5075, 5000]"


def test_the_run_type_description_names_every_binding_limit() -> None:
    description = load_adapter(ADAPTER).manifest["run_types"][0]["description"]
    limits = RESULT["$defs"]["counts"]["propertyNames"]["enum"]
    assert [limit for limit in limits if limit not in description] == []


def test_storage_test_load_is_not_scaled_by_peak_load_level(engine_python: Path) -> None:
    # At peak_load_level=0 the base loads are zero, but the storage test load still draws its
    # full kW; with Solution.LoadMult=0 it drew 0 kW and every node hit max_kw_reached (#141).
    probe = (
        "from gta_opendss_hca import hca\n"
        "inputs = {'feeder': 'synthetic_25bus', 'step_kw': 500, 'max_kw': 5000,\n"
        "          'pv_load_level': 0.3, 'peak_load_level': 0.0,\n"
        "          'voltage_min_pu': 0.95, 'voltage_max_pu': 1.05, 'thermal_limit_pct': 100}\n"
        "res, _, _ = hca.run(inputs)\n"
        "assert res['storage_hosting_capacity_kw']['min'] < 5000, res\n"
        "assert res['storage_binding_limit_counts'].get('thermal', 0) > 0, res\n"
        "assert res['pv_hosting_capacity_kw'] == "
        "{'min': 3000, 'median': 4500.0, 'max': 5000}, res\n"
        "print('ok', res['storage_hosting_capacity_kw'])\n"
    )
    proc = subprocess.run(
        [str(engine_python), "-I", "-c", probe], capture_output=True, text=True, timeout=120
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert proc.stdout.startswith("ok ")


def test_loads_stay_constant_power_across_the_voltage_band(engine_python: Path) -> None:
    # Base loads default to Vminpu=0.95/Vmaxpu=1.05, right on the default voltage limits (#141).
    probe = (
        "from gta_opendss_hca import hca\n"
        "c = hca.open_feeder('synthetic_25bus')\n"
        "base = hca._base_loads(c)\n"
        "inputs = {'feeder': 'synthetic_25bus', 'step_kw': 500, 'max_kw': 500,\n"
        "          'pv_load_level': 0.3, 'peak_load_level': 1.0,\n"
        "          'voltage_min_pu': 0.95, 'voltage_max_pu': 1.05, 'thermal_limit_pct': 100}\n"
        "hca._capacity(c, base, 't1', 'storage', inputs)\n"
        "hca._capacity(c, base, 't1', 'pv', inputs)\n"
        "idx = c.Loads.First\n"
        "assert idx\n"
        "while idx:\n"
        "    assert c.Loads.Vminpu == 0.0 and c.Loads.Vmaxpu == 2.0, (\n"
        "        c.Loads.Name, c.Loads.Vminpu, c.Loads.Vmaxpu)\n"
        "    idx = c.Loads.Next\n"
        "c.Generators.Name = 'hca_pv_t1'\n"
        "assert c.Generators.Vminpu == 0.0 and c.Generators.Vmaxpu == 2.0\n"
        "print('ok')\n"
    )
    proc = subprocess.run(
        [str(engine_python), "-I", "-c", probe], capture_output=True, text=True, timeout=120
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert proc.stdout.strip() == "ok"


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"feeder": "../feeders/synthetic_25bus"}, "feeder must be one of"),
        ({"step_kw": 1, "max_kw": 5000}, "1 to 1000 steps"),
        ({"peak_load_level": 2.0}, "storage load level the feeder breaks undervoltage"),
    ],
)
def test_a_direct_run_refuses_what_it_cannot_answer(
    engine_python: Path, tmp_path: Path, change: dict[str, Any], message: str
) -> None:
    (tmp_path / "input.json").write_text(
        json.dumps(with_defaults(INPUT, golden_inputs()) | change), encoding="utf-8"
    )
    args = ["run", "--run-type", "node_hosting_capacity", "--input", "input.json"]
    proc = subprocess.run(
        [str(engine_python), "-I", "-m", "gta_opendss_hca", *args, "--out", str(tmp_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
    )
    output = json.loads(proc.stdout)
    assert schema_error(spec_schema("run-output"), output) is None
    assert output["status"] == "failed"
    assert message in output["error"]["message"]


@pytest.mark.parametrize("case", ["node_hosting_capacity", "half_peak"])
def test_a_hub_run_matches_the_golden_result(data_root: Path, case: str) -> None:
    adapter = load_adapter(ADAPTER)
    inputs = json.loads((GOLDEN / f"{case}.input.json").read_text(encoding="utf-8"))

    runner = Runner(data_root, GOLDEN)
    run = runner.wait(runner.start(adapter, "node_hosting_capacity", inputs))

    record = run.evidence
    assert record["activity"]["status"] == "succeeded", record["activity"].get("error")
    assert schema_error(spec_schema("evidence"), record) is None
    expected = json.loads((GOLDEN / f"{case}.result.json").read_text("utf-8"))
    assert record["entity"]["normalized_result"] == expected
    assert record["activity"]["engine"] == {"name": "OpenDSS (DSS-Python)", "version": "0.15.7"}
    raw = json.loads((run.folder / "raw_result.json").read_text(encoding="utf-8"))
    assert len(raw["nodes"]) == expected["nodes_tested"]
