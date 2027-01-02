"""The TESPy heat_pump_design adapter on the real engine, built from its own lock."""

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hub.loader import load_adapter, schema_error, spec_schema
from hub.runner import Runner, adapter_python
from hub.staging import with_defaults

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "adapters" / "tespy"
SCHEMAS = ADAPTER / "schemas"
HELPER = Path(__file__).with_name("direct_coolprop_hp.py")


def near(value: Any, **tolerance: Any) -> Any:
    return pytest.approx(value, **tolerance)  # pyright: ignore[reportUnknownMemberType]


@pytest.fixture(scope="session")
def engine_python(data_root: Path) -> Path:
    return adapter_python(load_adapter(ADAPTER), data_root)


def run_cli(python: Path, folder: Path, inputs: dict[str, Any]) -> dict[str, Any]:
    """Run the TESPy CLI with schema-validated inputs and check the run-output contract."""
    folder.mkdir(parents=True, exist_ok=True)
    schema = json.loads((SCHEMAS / "heat_pump_design.input.json").read_text("utf-8"))
    assert schema_error(schema, inputs) is None
    (folder / "input.json").write_text(json.dumps(with_defaults(schema, inputs)), encoding="utf-8")
    args = ["run", "--run-type", "heat_pump_design", "--input", "input.json", "--out", str(folder)]
    proc = subprocess.run(
        [str(python), "-I", "-m", "gta_tespy", *args],
        cwd=folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    output = json.loads(proc.stdout)
    assert schema_error(spec_schema("run-output"), output) is None
    if output["status"] == "succeeded":
        result_schema = json.loads((SCHEMAS / "heat_pump_design.result.json").read_text("utf-8"))
        assert schema_error(result_schema, output["normalized_result"]) is None
    return output


def run_direct_coolprop(python: Path, inputs: dict[str, Any]) -> dict[str, float | None]:
    """Solve the same thermodynamic cycle independently via CoolProp.CoolProp.PropsSI."""
    proc = subprocess.run(
        [str(python), "-I", str(HELPER)],
        input=json.dumps(inputs),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def run_batch(
    python: Path, root: Path, jobs: list[tuple[str, dict[str, Any]]]
) -> dict[str, dict[str, Any]]:
    def _one(job: tuple[str, dict[str, Any]]) -> tuple[str, dict[str, Any]]:
        name, payload = job
        return name, run_cli(python, root / name, payload)

    with ThreadPoolExecutor(3) as pool:
        return dict(pool.map(_one, jobs))


def test_matches_independent_coolprop_cycle_across_all_seven_refrigerants(
    engine_python: Path, tmp_path: Path
) -> None:
    jobs: list[tuple[str, dict[str, Any]]] = [
        (
            "water_r290_district",
            {
                "heat_output_kw": 2000.0,
                "source_in_c": 20.0,
                "source_out_c": 12.0,
                "sink_in_c": 50.0,
                "sink_out_c": 75.0,
                "refrigerant": "R290",
            },
        ),
        (
            "water_r134a_saturated",
            {
                "heat_output_kw": 1000.0,
                "source_in_c": 20.0,
                "source_out_c": 12.0,
                "sink_in_c": 50.0,
                "sink_out_c": 75.0,
                "refrigerant": "R134a",
                "superheat_k": 0.0,
                "subcooling_k": 0.0,
                "motor_efficiency": 1.0,
            },
        ),
        (
            "water_r1234ze_industrial",
            {
                "heat_output_kw": 1500.0,
                "source_in_c": 35.0,
                "source_out_c": 25.0,
                "sink_in_c": 65.0,
                "sink_out_c": 90.0,
                "refrigerant": "R1234ze(E)",
                "compressor_isentropic_efficiency": 0.80,
                "superheat_k": 8.0,
                "subcooling_k": 3.0,
            },
        ),
        (
            "water_r1233zd_high_temp",
            {
                "heat_output_kw": 3000.0,
                "source_in_c": 60.0,
                "source_out_c": 50.0,
                "sink_in_c": 100.0,
                "sink_out_c": 130.0,
                "refrigerant": "R1233zd(E)",
                "superheat_k": 10.0,
                "subcooling_k": 2.0,
            },
        ),
        (
            "water_r600a_dry_superheated",
            {
                "heat_output_kw": 1000.0,
                "source_in_c": 30.0,
                "source_out_c": 20.0,
                "sink_in_c": 50.0,
                "sink_out_c": 75.0,
                "refrigerant": "R600a",
                "superheat_k": 12.0,
                "subcooling_k": 2.0,
            },
        ),
        (
            "water_r600_high_temp_superheated",
            {
                "heat_output_kw": 1200.0,
                "source_in_c": 55.0,
                "source_out_c": 40.0,
                "sink_in_c": 85.0,
                "sink_out_c": 115.0,
                "refrigerant": "R600",
                "superheat_k": 15.0,
                "subcooling_k": 2.0,
            },
        ),
        (
            "air_r290_space_heating",
            {
                "heat_output_kw": 500.0,
                "source_fluid": "Air",
                "source_in_c": 7.0,
                "source_out_c": 2.0,
                "sink_in_c": 35.0,
                "sink_out_c": 55.0,
                "refrigerant": "R290",
            },
        ),
        (
            "gliding_sink_subcooled_second_law",
            {
                "heat_output_kw": 1000.0,
                "source_in_c": 9.8,
                "source_out_c": 9.7,
                "sink_in_c": 9.9,
                "sink_out_c": 35.0,
                "refrigerant": "R134a",
                "evaporator_pinch_k": 0.05,
                "condenser_pinch_k": 0.05,
                "subcooling_k": 25.0,
                "superheat_k": 0.0,
                "compressor_isentropic_efficiency": 1.0,
                "motor_efficiency": 1.0,
            },
        ),
    ]
    outputs = run_batch(engine_python, tmp_path, jobs)

    for case_name, inputs in jobs:
        output = outputs[case_name]
        assert output["status"] == "succeeded", f"{case_name}: {output.get('error')}"
        res = output["normalized_result"]
        expected = run_direct_coolprop(engine_python, inputs)

        for key, ref_val in expected.items():
            if ref_val is None:
                assert res[key] is None, f"{case_name}:{key}"
            else:
                assert res[key] == near(ref_val, rel=1e-4, abs=1e-4), f"{case_name}:{key}"

        # First law: Q_cond = Q_evap + P_shaft
        assert res["heat_output_kw"] == near(
            res["evaporator_heat_kw"] + res["compressor_shaft_power_kw"], rel=1e-5
        )
        # Second law: real COP strictly below Lorenz upper bound even with large gliding subcooling
        assert res["lorenz_cop"] is not None
        assert 1.0 < res["cycle_cop"] < res["lorenz_cop"]
        assert 0.0 < res["second_law_efficiency"] < 1.0

        raw = json.loads((tmp_path / case_name / "raw_result.json").read_text("utf-8"))
        assert len(raw["state_points"]) == 8
        assert raw["heat_exchangers"]["evaporator"]["min_pinch_k"] == near(
            res["evaporator_min_pinch_k"], rel=1e-5
        )

    # Air case evaporates at -3 C and emits the frost/defrost warning (no duplicate subprocess)
    assert any(
        "frost" in w.lower() or "defrost" in w.lower()
        for w in outputs["air_r290_space_heating"]["warnings"]
    )


def test_physical_sensitivities_lift_efficiency_and_motor(
    engine_python: Path, tmp_path: Path
) -> None:
    base: dict[str, Any] = {
        "heat_output_kw": 1000.0,
        "source_in_c": 20.0,
        "source_out_c": 12.0,
        "sink_in_c": 45.0,
        "sink_out_c": 65.0,
        "refrigerant": "R290",
    }
    outputs = run_batch(
        engine_python,
        tmp_path,
        [
            ("base", base),
            ("lift", base | {"sink_in_c": 60.0, "sink_out_c": 85.0}),
            ("comp", base | {"compressor_isentropic_efficiency": 0.88}),
            ("mot", base | {"motor_efficiency": 1.0}),
        ],
    )
    r_base = outputs["base"]["normalized_result"]
    r_lift = outputs["lift"]["normalized_result"]
    r_comp = outputs["comp"]["normalized_result"]
    r_mot = outputs["mot"]["normalized_result"]

    assert r_lift["cop"] < r_base["cop"]
    assert r_lift["pressure_ratio"] > r_base["pressure_ratio"]
    assert r_comp["cop"] > r_base["cop"]
    assert r_comp["compressor_discharge_c"] < r_base["compressor_discharge_c"]
    assert r_mot["cycle_cop"] == near(r_base["cycle_cop"], rel=1e-6)
    assert r_mot["cop"] == near(r_mot["cycle_cop"], rel=1e-6)
    assert r_base["cop"] == near(r_mot["cop"] * 0.95, rel=1e-6)


def test_honest_refusals_cover_wet_compression_valve_exit_eos_and_bounds(
    engine_python: Path, tmp_path: Path
) -> None:
    base: dict[str, Any] = {
        "heat_output_kw": 1000.0,
        "source_in_c": 20.0,
        "source_out_c": 12.0,
        "sink_in_c": 50.0,
        "sink_out_c": 75.0,
        "refrigerant": "R290",
    }
    cases: list[tuple[str, dict[str, Any], str]] = [
        ("source_not_cooling", base | {"source_in_c": 15.0, "source_out_c": 15.0}, "source_out_c"),
        ("sink_not_heating", base | {"sink_in_c": 70.0, "sink_out_c": 70.0}, "sink_out_c"),
        (
            "no_temperature_lift",
            base
            | {"source_in_c": 80.0, "source_out_c": 70.0, "sink_in_c": 50.0, "sink_out_c": 75.0},
            "source_in_c",
        ),
        (
            "freezing_source_water",
            base | {"source_fluid": "Water", "source_in_c": 6.0, "source_out_c": 0.5},
            "freez",
        ),
        (
            "evaporator_superheat_cross",
            base | {"evaporator_pinch_k": 5.0, "superheat_k": 15.0},
            "superheat",
        ),
        (
            "condenser_subcooling_cross",
            base | {"sink_in_c": 65.0, "condenser_pinch_k": 5.0, "subcooling_k": 16.0},
            "subcooling",
        ),
        (
            "subcooling_below_evap",
            base
            | {
                "source_in_c": 45.0,
                "source_out_c": 40.0,
                "sink_in_c": 20.0,
                "sink_out_c": 50.0,
                "evaporator_pinch_k": 5.0,
                "condenser_pinch_k": 5.0,
                "subcooling_k": 21.0,
            },
            "evaporating",
        ),
        (
            "supercritical_r290",
            base
            | {"source_in_c": 25.0, "source_out_c": 15.0, "sink_in_c": 70.0, "sink_out_c": 92.0},
            "critical",
        ),
        (
            "sub_triple_r717",
            {
                "heat_output_kw": 500.0,
                "source_fluid": "Air",
                "source_in_c": -40.0,
                "source_out_c": -45.0,
                "sink_in_c": 10.0,
                "sink_out_c": 30.0,
                "evaporator_pinch_k": 28.0,
                "superheat_k": 0.0,
                "subcooling_k": 0.0,
                "refrigerant": "R717",
            },
            "triple",
        ),
        (
            "wet_discharge_r600a",
            {
                "heat_output_kw": 1000.0,
                "source_in_c": 30.0,
                "source_out_c": 20.0,
                "sink_in_c": 50.0,
                "sink_out_c": 75.0,
                "refrigerant": "R600a",
                "compressor_isentropic_efficiency": 0.95,
                "superheat_k": 0.0,
                "subcooling_k": 0.0,
            },
            "two-phase",
        ),
        (
            # R1: R600 re-evaporates before discharge (phase2=='g') yet drops to x~0.948 mid-way.
            "mid_compressor_wet_r600",
            {
                "heat_output_kw": 1000.0,
                "source_in_c": 70.0,
                "source_out_c": 65.0,
                "sink_in_c": 100.0,
                "sink_out_c": 143.0,
                "refrigerant": "R600",
                "superheat_k": 0.0,
                "subcooling_k": 2.0,
            },
            "mid-compressor wet",
        ),
        (
            # R3: 100% vapor flash through expansion valve on high-lift dry fluid (phase4=='g').
            "valve_full_flash_r600",
            {
                "heat_output_kw": 1000.0,
                "source_in_c": 40.0,
                "source_out_c": 20.0,
                "sink_in_c": 80.0,
                "sink_out_c": 140.0,
                "refrigerant": "R600",
                "superheat_k": 15.0,
                "subcooling_k": 2.0,
            },
            "expansion valve exit is not two-phase",
        ),
        (
            # R3: subcooled liquid valve exit near critical point (phase4=='l').
            "valve_subcooled_liquid_r290",
            {
                "heat_output_kw": 1000.0,
                "source_in_c": 67.0,
                "source_out_c": 66.9,
                "sink_in_c": 5.0,
                "sink_out_c": 93.0,
                "refrigerant": "R290",
                "evaporator_pinch_k": 0.05,
                "condenser_pinch_k": 0.05,
                "subcooling_k": 25.0,
                "superheat_k": 0.0,
            },
            "expansion valve exit is not two-phase",
        ),
        (
            # R5: R1234ze(E) discharge exceeds CoolProp EOS T_max (146.85 C).
            "eos_tmax_r1234ze",
            {
                "heat_output_kw": 500.0,
                "source_fluid": "Air",
                "source_in_c": -15.0,
                "source_out_c": -20.0,
                "sink_in_c": 70.0,
                "sink_out_c": 100.0,
                "refrigerant": "R1234ze(E)",
                "compressor_isentropic_efficiency": 0.55,
            },
            "equation-of-state upper limit",
        ),
    ]
    outputs = run_batch(engine_python, tmp_path, [(n, p) for n, p, _ in cases])
    for name, _, expected in cases:
        out = outputs[name]
        assert out["status"] == "failed", f"{name} unexpectedly succeeded: {out}"
        assert expected in out["error"]["message"].lower(), f"{name}: {out['error']['message']}"


def test_engineering_warnings_cover_every_warning_branch(
    engine_python: Path, tmp_path: Path
) -> None:
    jobs: list[tuple[str, dict[str, Any]]] = [
        (
            # High discharge (> 150 C) on R717
            "nh3_discharge",
            {
                "heat_output_kw": 1000.0,
                "source_in_c": 20.0,
                "source_out_c": 12.0,
                "sink_in_c": 50.0,
                "sink_out_c": 75.0,
                "refrigerant": "R717",
            },
        ),
        (
            # Sub-atmospheric suction (< 1.01325 bar) and high pressure ratio (> 8) on R1233zd(E)
            "vacuum_and_pr",
            {
                "heat_output_kw": 1000.0,
                "source_in_c": 22.0,
                "source_out_c": 15.0,
                "sink_in_c": 65.0,
                "sink_out_c": 95.0,
                "refrigerant": "R1233zd(E)",
                "superheat_k": 10.0,
            },
        ),
        (
            # R4: Water source_out_c=4.5 C with 5 K pinch -> T_evap=-0.5 C (evaporator freeze risk)
            # plus tighter evap/cond terminal approaches due to superheat/subcooling
            "water_freeze_and_tight_pinch",
            {
                "heat_output_kw": 1000.0,
                "source_fluid": "Water",
                "source_in_c": 7.0,
                "source_out_c": 4.5,
                "sink_in_c": 53.0,
                "sink_out_c": 55.0,
                "refrigerant": "R290",
                "evaporator_pinch_k": 5.0,
                "condenser_pinch_k": 5.0,
                "superheat_k": 5.0,
                "subcooling_k": 4.0,
            },
        ),
        (
            # R5: Low eta_s + low motor_efficiency -> cop <= 1.0 warning
            "low_cop",
            {
                "heat_output_kw": 1000.0,
                "source_in_c": 20.0,
                "source_out_c": 12.0,
                "sink_in_c": 50.0,
                "sink_out_c": 75.0,
                "refrigerant": "R290",
                "compressor_isentropic_efficiency": 0.40,
                "motor_efficiency": 0.50,
            },
        ),
        (
            # R2: Overlapping source/sink glides -> lorenz_cop is None + overlap warning
            "overlapping_glides",
            {
                "heat_output_kw": 1000.0,
                "source_in_c": 50.0,
                "source_out_c": 40.0,
                "sink_in_c": 10.0,
                "sink_out_c": 55.0,
                "refrigerant": "R290",
                "evaporator_pinch_k": 5.0,
                "condenser_pinch_k": 5.0,
                "superheat_k": 5.0,
                "subcooling_k": 2.0,
            },
        ),
    ]
    outputs = run_batch(engine_python, tmp_path, jobs)

    nh3 = outputs["nh3_discharge"]
    assert nh3["status"] == "succeeded", nh3.get("error")
    nh3_res = nh3["normalized_result"]
    nh3_expected = run_direct_coolprop(engine_python, jobs[0][1])
    for key, ref_val in nh3_expected.items():
        if ref_val is None:
            assert nh3_res[key] is None, f"nh3_discharge:{key}"
        else:
            assert nh3_res[key] == near(ref_val, rel=1e-4, abs=1e-4), f"nh3_discharge:{key}"
    assert nh3_res["compressor_discharge_c"] > 150.0
    assert any("discharge" in w.lower() for w in nh3["warnings"])

    vac = outputs["vacuum_and_pr"]
    assert vac["status"] == "succeeded", vac.get("error")
    assert vac["normalized_result"]["evaporator_pressure_bar"] < 1.01325
    assert vac["normalized_result"]["pressure_ratio"] > 8.0
    assert any("sub-atmospheric" in w.lower() for w in vac["warnings"])
    assert any("pressure ratio" in w.lower() for w in vac["warnings"])

    wf = outputs["water_freeze_and_tight_pinch"]
    assert wf["status"] == "succeeded", wf.get("error")
    assert wf["normalized_result"]["evaporating_temp_c"] == near(-0.5, abs=1e-3)
    assert wf["normalized_result"]["evaporator_min_pinch_k"] == near(2.5, abs=1e-3)
    assert wf["normalized_result"]["condenser_min_pinch_k"] == near(3.0, abs=1e-3)
    assert any("freezing" in w.lower() for w in wf["warnings"])
    assert any("evaporator hot-end approach" in w.lower() for w in wf["warnings"])
    assert any("condenser cold-end approach" in w.lower() for w in wf["warnings"])

    lc = outputs["low_cop"]
    assert lc["status"] == "succeeded", lc.get("error")
    assert lc["normalized_result"]["cop"] < 1.0
    assert any("resistance" in w.lower() for w in lc["warnings"])

    ov = outputs["overlapping_glides"]
    assert ov["status"] == "succeeded", ov.get("error")
    assert ov["normalized_result"]["lorenz_cop"] is None
    assert ov["normalized_result"]["second_law_efficiency"] is None
    assert any("overlap" in w.lower() for w in ov["warnings"])


def test_version_and_runner_end_to_end(data_root: Path, tmp_path: Path) -> None:
    adapter = load_adapter(ADAPTER)
    python = adapter_python(adapter, data_root)
    proc = subprocess.run(
        [str(python), "-I", "-m", "gta_tespy", "version"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=True,
    )
    ver = json.loads(proc.stdout)["engine_version"]
    assert ver.startswith("0.12.")

    runner = Runner(data_root, tmp_path)
    run_id = runner.start(
        adapter,
        "heat_pump_design",
        {
            "heat_output_kw": 2000.0,
            "source_in_c": 20.0,
            "source_out_c": 12.0,
            "sink_in_c": 50.0,
            "sink_out_c": 75.0,
            "refrigerant": "R290",
        },
    )
    finished = runner.wait(run_id)
    assert finished.evidence["activity"]["status"] == "succeeded", finished.evidence["activity"]
    assert finished.evidence["entity"]["normalized_result"]["cop"] == near(2.452, rel=1e-2)
