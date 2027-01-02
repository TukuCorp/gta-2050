"""The oemof-solph storage_dispatch adapter on the real engine, built from its own lock."""

import csv
import json
import math
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hub.loader import load_adapter, schema_error, spec_schema
from hub.runner import Runner, adapter_python
from hub.staging import with_defaults

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "adapters" / "oemof-solph"
SCHEMAS = ADAPTER / "schemas"
HOURS = 8760


def near(value: Any, **tolerance: Any) -> Any:
    return pytest.approx(value, **tolerance)  # pyright: ignore[reportUnknownMemberType]


def csv_series(column: str, values: list[float]) -> str:
    return "\n".join([column, *(f"{v:.6g}" for v in values)]) + "\n"


def repeating_day(day: list[float]) -> list[float]:
    assert len(day) == 24
    return day * 365


@pytest.fixture(scope="session")
def engine_python(data_root: Path) -> Path:
    return adapter_python(load_adapter(ADAPTER), data_root)


def run_cli(
    python: Path,
    folder: Path,
    *,
    load_csv: str,
    tariff_csv: str,
    generation_csv: str | None = None,
    **params: Any,
) -> dict[str, Any]:
    """Run the oemof-solph CLI with schema-validated inputs and check the run-output contract."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "load.csv").write_text(load_csv, encoding="utf-8")
    (folder / "tariff.csv").write_text(tariff_csv, encoding="utf-8")
    inputs: dict[str, Any] = {
        "load_profile": str(folder / "load.csv"),
        "tariff": str(folder / "tariff.csv"),
        "battery_energy_kwh": 100.0,
        "battery_power_kw": 20.0,
    } | params
    if generation_csv is not None:
        (folder / "gen.csv").write_text(generation_csv, encoding="utf-8")
        inputs["generation_profile"] = str(folder / "gen.csv")

    schema = json.loads((SCHEMAS / "storage_dispatch.input.json").read_text("utf-8"))
    assert schema_error(schema, inputs) is None
    (folder / "input.json").write_text(json.dumps(with_defaults(schema, inputs)), encoding="utf-8")
    args = ["run", "--run-type", "storage_dispatch", "--input", "input.json", "--out", str(folder)]
    proc = subprocess.run(
        [str(python), "-I", "-m", "gta_oemof_solph", *args],
        cwd=folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    assert proc.returncode == 0, proc.stderr
    output = json.loads(proc.stdout)
    assert schema_error(spec_schema("run-output"), output) is None
    if output["status"] == "succeeded":
        result_schema = json.loads((SCHEMAS / "storage_dispatch.result.json").read_text("utf-8"))
        assert schema_error(result_schema, output["normalized_result"]) is None
    return output


def test_tou_arbitrage_matches_closed_form_solution_and_invariants(
    engine_python: Path, tmp_path: Path
) -> None:
    # Each day: 8h off-peak ($0.10), 8h peak ($0.30), 8h off-peak ($0.10); flat 15 kW load.
    # Usable swing = (1.0 - 0.1) * 100 = 90 kWh/day; eta_c = eta_d = 0.9.
    # Deliverable per day = 90 * 0.9 = 81 kWh (< 120 kWh peak load, < 160 kWh peak power limit).
    # Charge needed per day = 90 / 0.9 = 100 kWh (feasible in off-peak at 20 kW).
    # Daily baseline bill = 16 * 15 * 0.10 + 8 * 15 * 0.30 = $60.00 -> $21,900/yr.
    # Daily savings = 81 * 0.30 - 100 * 0.10 = $14.30 -> $5,219.50/yr.
    # Optimized annual bill = $16,680.50.
    load = repeating_day([15.0] * 24)
    rates = repeating_day([0.10] * 8 + [0.30] * 8 + [0.10] * 8)
    output = run_cli(
        engine_python,
        tmp_path,
        load_csv=csv_series("load_kw", load),
        tariff_csv=csv_series("rate_per_kwh", rates),
        battery_energy_kwh=100.0,
        battery_power_kw=20.0,
        charge_efficiency=0.9,
        discharge_efficiency=0.9,
        min_soc_fraction=0.1,
        max_soc_fraction=1.0,
        initial_soc_fraction=0.5,
    )

    assert output["status"] == "succeeded", output.get("error")
    assert output["warnings"] == []
    res = output["normalized_result"]
    assert res["annual_load_kwh"] == near(15.0 * HOURS, rel=1e-6)
    assert res["annual_generation_kwh"] == 0.0
    assert res["baseline_bill"] == near(60.0 * 365, rel=1e-6)
    assert res["optimized_bill"] == near(45.70 * 365, rel=1e-6)
    assert res["annual_bill_savings"] == near(14.30 * 365, rel=1e-6)
    assert res["net_annual_savings"] == near(14.30 * 365, rel=1e-6)
    assert res["annual_degradation_cost"] == 0.0
    assert sum(res["monthly_bill_savings"]) == near(res["annual_bill_savings"], abs=0.5)
    assert res["battery_charge_kwh"] == near(100.0 * 365, rel=1e-5)
    assert res["battery_discharge_kwh"] == near(81.0 * 365, rel=1e-5)
    assert res["equivalent_full_cycles"] == near(81.0 * 365 / 100.0, rel=1e-5)
    assert res["grid_export_kwh"] == 0.0
    assert res["curtailed_kwh"] == 0.0
    assert res["self_consumption_ratio"] is None
    assert res["solver"].startswith("HiGHS ")

    raw = json.loads((tmp_path / "raw_result.json").read_text("utf-8"))
    imp = raw["grid_import_kw"]
    chg = raw["battery_charge_kw"]
    dis = raw["battery_discharge_kw"]
    soc = raw["battery_soc_kwh"]
    assert all(len(raw[k]) == HOURS for k in raw)
    # Conservation and bounds on every single hour
    prev_soc = 50.0
    for t in range(HOURS):
        assert imp[t] + dis[t] - chg[t] == near(load[t], abs=1e-4)
        assert min(chg[t], dis[t]) < 1e-4
        expected_soc = prev_soc + 0.9 * chg[t] - dis[t] / 0.9
        assert soc[t] == near(expected_soc, abs=1e-4)
        assert 10.0 - 1e-4 <= soc[t] <= 100.0 + 1e-4
        prev_soc = soc[t]
    assert soc[-1] == near(50.0, abs=1e-4)


def test_solar_curtailment_and_grid_charging_flag_match_closed_form(
    engine_python: Path, tmp_path: Path
) -> None:
    # Each day: flat 10 kW load, 100 kW solar during hours 8..15 (800 kWh solar, 80 kWh day load).
    # Flat $0.10/kWh import, $0 export. Battery: 100 kWh, 50 kW, eta=0.9, min_soc=0.1, init=0.5.
    # Battery absorbs 100 kWh/day of surplus solar, delivers 81 kWh/day at night.
    # Remaining night import = 160 - 81 = 79 kWh/day -> bill = $7.90/day ($2,883.50/yr).
    # Baseline bill without battery = 160 * 0.10 = $16.00/day ($5,840.00/yr).
    # Curtailment = 800 - 80 (direct) - 100 (charge) = 620 kWh/day.
    load = repeating_day([10.0] * 24)
    solar = repeating_day([0.0] * 8 + [100.0] * 8 + [0.0] * 8)
    rates = repeating_day([0.10] * 24)

    output = run_cli(
        engine_python,
        tmp_path / "solar_only",
        load_csv=csv_series("load_kw", load),
        tariff_csv=csv_series("rate_per_kwh", rates),
        generation_csv=csv_series("generation_kw", solar),
        battery_energy_kwh=100.0,
        battery_power_kw=50.0,
        charge_efficiency=0.9,
        discharge_efficiency=0.9,
        min_soc_fraction=0.1,
        max_soc_fraction=1.0,
        initial_soc_fraction=0.5,
        allow_grid_charging=False,
    )

    assert output["status"] == "succeeded", output.get("error")
    res = output["normalized_result"]
    assert res["baseline_bill"] == near(16.0 * 365, rel=1e-6)
    assert res["optimized_bill"] == near(7.90 * 365, rel=1e-6)
    assert res["annual_bill_savings"] == near(8.10 * 365, rel=1e-6)
    assert res["battery_charge_kwh"] == near(100.0 * 365, rel=1e-5)
    assert res["battery_discharge_kwh"] == near(81.0 * 365, rel=1e-5)
    assert res["curtailed_kwh"] == near(620.0 * 365, rel=1e-5)
    assert res["grid_export_kwh"] == 0.0
    assert res["self_consumption_ratio"] == near(180.0 / 800.0, rel=1e-4)

    raw = json.loads((tmp_path / "solar_only" / "raw_result.json").read_text("utf-8"))
    # No simultaneous charge+discharge even during heavy zero-cost curtailment
    assert (
        max(
            min(c, d)
            for c, d in zip(raw["battery_charge_kw"], raw["battery_discharge_kw"], strict=True)
        )
        < 1e-4
    )
    # With allow_grid_charging=False, battery never charges when solar is zero
    assert all(raw["battery_charge_kw"][t] < 1e-4 for t in range(HOURS) if solar[t] == 0.0)


def test_degradation_cost_threshold_stops_unprofitable_cycling(
    engine_python: Path, tmp_path: Path
) -> None:
    # Arbitrage profit per kWh discharged = peak - off_peak / (eta_c * eta_d)
    # = 0.25 - 0.10 / 0.81 = 0.126543 $/kWh.
    # Below threshold ($0.10/kWh) -> full cycling; above ($0.15/kWh) -> zero cycling + idle warning.
    load = repeating_day([15.0] * 24)
    rates = repeating_day([0.10] * 8 + [0.25] * 8 + [0.10] * 8)
    common: dict[str, Any] = {
        "load_csv": csv_series("load_kw", load),
        "tariff_csv": csv_series("rate_per_kwh", rates),
        "battery_energy_kwh": 100.0,
        "battery_power_kw": 20.0,
        "charge_efficiency": 0.9,
        "discharge_efficiency": 0.9,
    }
    profitable = run_cli(engine_python, tmp_path / "low", degradation_cost_per_kwh=0.10, **common)
    idle = run_cli(engine_python, tmp_path / "high", degradation_cost_per_kwh=0.15, **common)

    low_res = profitable["normalized_result"]
    assert low_res["battery_discharge_kwh"] == near(81.0 * 365, rel=1e-5)
    assert low_res["annual_degradation_cost"] == near(81.0 * 365 * 0.10, rel=1e-5)
    assert low_res["net_annual_savings"] > 0

    high_res = idle["normalized_result"]
    assert high_res["battery_discharge_kwh"] == 0.0
    assert high_res["annual_bill_savings"] == 0.0
    assert high_res["annual_degradation_cost"] == 0.0
    assert any("did not cycle" in w.lower() for w in idle["warnings"])


def test_pvlib_to_oemof_solph_chain_agrees_with_independent_direct_highs_lp(
    engine_python: Path, data_root: Path, tmp_path: Path
) -> None:
    # Real synthetic weather -> pvlib pv_yield -> oemof-solph storage_dispatch on real site load/TOU
    weather = tmp_path / "weather.epw"
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "synthetic_weather.py"), str(weather)],
        check=True,
    )
    golden_reopt = ROOT / "tests" / "golden" / "reopt-api"
    (tmp_path / "load_8760_kw.csv").write_text(
        (golden_reopt / "load_8760_kw.csv").read_text("utf-8"), encoding="utf-8"
    )
    (tmp_path / "tou_rates_8760.csv").write_text(
        (golden_reopt / "tou_rates_8760.csv").read_text("utf-8"), encoding="utf-8"
    )

    runner = Runner(data_root, tmp_path)
    pv = runner.wait(
        runner.start(
            load_adapter(ROOT / "adapters" / "pvlib"),
            "pv_yield",
            {"weather": "weather.epw", "dc_capacity_kw": 600, "tilt_deg": 30, "azimuth_deg": 180},
        )
    )
    assert pv.evidence["activity"]["status"] == "succeeded", pv.evidence["activity"].get("error")

    dispatch_inputs: dict[str, Any] = {
        "load_profile": "load_8760_kw.csv",
        "tariff": "tou_rates_8760.csv",
        "generation_profile": f"{pv.folder.name}/raw_result.json",
        "generation_pointer": "/generation_kw",
        "battery_energy_kwh": 1000.0,
        "battery_power_kw": 250.0,
        "charge_efficiency": 0.95,
        "discharge_efficiency": 0.95,
        "min_soc_fraction": 0.1,
        "max_soc_fraction": 1.0,
        "initial_soc_fraction": 0.5,
        "self_discharge_per_hour": 0.0001,
        "export_price_per_kwh": 0.03,
        "degradation_cost_per_kwh": 0.01,
        "allow_grid_charging": True,
    }
    dispatch = runner.wait(runner.start(load_adapter(ADAPTER), "storage_dispatch", dispatch_inputs))
    ev = dispatch.evidence
    assert ev["activity"]["status"] == "succeeded", ev["activity"].get("error")
    assert ev["activity"]["engine"] == {"name": "oemof-solph", "version": "0.6.7"}
    assert pv.folder.name in json.dumps(ev["wasDerivedFrom"])

    # Independent direct HiGHS LP check (bypasses oemof-solph and pyomo completely)
    with (golden_reopt / "load_8760_kw.csv").open(encoding="utf-8") as f:
        load_vals = [float(row["load_kw"]) for row in csv.DictReader(f)]
    with (golden_reopt / "tou_rates_8760.csv").open(encoding="utf-8") as f:
        rate_vals = [float(row["rate_per_kwh"]) for row in csv.DictReader(f)]
    gen_vals = json.loads((pv.folder / "raw_result.json").read_text("utf-8"))["generation_kw"]

    direct_in = tmp_path / "direct_in.json"
    direct_in.write_text(
        json.dumps(
            {
                "load_kw": load_vals,
                "rates": rate_vals,
                "generation_kw": gen_vals,
                "battery_energy_kwh": 1000.0,
                "battery_power_kw": 250.0,
                "charge_efficiency": 0.95,
                "discharge_efficiency": 0.95,
                "min_soc_fraction": 0.1,
                "max_soc_fraction": 1.0,
                "initial_soc_fraction": 0.5,
                "self_discharge_per_hour": 0.0001,
                "export_price_per_kwh": 0.03,
                "degradation_cost_per_kwh": 0.01,
                "allow_grid_charging": True,
            }
        ),
        encoding="utf-8",
    )
    script = Path(__file__).with_name("direct_highs_dispatch.py")
    proc = subprocess.run(
        [str(engine_python), "-I", str(script), str(direct_in)],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, proc.stderr
    direct = json.loads(proc.stdout)

    ours = ev["entity"]["normalized_result"]
    assert ours["optimized_bill"] == near(direct["optimized_bill"], rel=1e-5)
    assert ours["grid_import_kwh"] == near(direct["grid_import_kwh"], rel=1e-5)
    assert ours["grid_export_kwh"] == near(direct["grid_export_kwh"], rel=1e-5)
    assert ours["curtailed_kwh"] == near(direct["curtailed_kwh"], abs=1e-2)
    assert ours["battery_charge_kwh"] == near(direct["battery_charge_kwh"], rel=1e-4)
    assert ours["battery_discharge_kwh"] == near(direct["battery_discharge_kwh"], rel=1e-4)
    assert ours["annual_bill_savings"] > 0


def refused_cases() -> list[tuple[str, str, str | None, dict[str, Any], str]]:
    """Inputs that cannot give an honest answer, and the error text each must include."""
    good_load = csv_series("load_kw", [10.0] * HOURS)
    good_tariff = csv_series("rate_per_kwh", [0.10] * HOURS)
    short_load = csv_series("load_kw", [10.0] * 100)
    neg_tariff = csv_series("rate_per_kwh", [-0.05] + [0.10] * (HOURS - 1))
    bad_col = csv_series("power_kw", [10.0] * HOURS)
    nan_load = "load_kw\nNaN\n" + "\n".join(["10.0"] * (HOURS - 1)) + "\n"
    unclosed_quote = 'load_kw\n"10.0\n' + "\n".join(["10.0"] * (HOURS - 1)) + "\n"
    extra_col = "load_kw\n10.0,20.0\n" + "\n".join(["10.0"] * (HOURS - 1)) + "\n"
    return [
        (bad_col, good_tariff, None, {}, "column named load_kw"),
        (short_load, good_tariff, None, {}, "8760 hourly rows, got 100"),
        (nan_load, good_tariff, None, {}, "row 1"),
        (unclosed_quote, good_tariff, None, {}, "quotation mark that is never closed"),
        (extra_col, good_tariff, None, {}, "more values"),
        (good_load, neg_tariff, None, {}, "row 1"),
        (
            good_load,
            good_tariff,
            None,
            {"min_soc_fraction": 0.8, "max_soc_fraction": 0.8},
            "less than max_soc_fraction",
        ),
        (
            good_load,
            good_tariff,
            None,
            {"min_soc_fraction": 0.2, "initial_soc_fraction": 0.1},
            "between min_soc_fraction and max_soc_fraction",
        ),
        (good_load, good_tariff, None, {"allow_grid_charging": False}, "allow_grid_charging"),
        (good_load, good_tariff, None, {"export_price_per_kwh": 0.10}, "export_price_per_kwh"),
        (good_load, good_tariff, None, {"export_price_per_kwh": 0.12}, "export_price_per_kwh"),
    ]


def test_inputs_it_cannot_answer_honestly_are_refused(engine_python: Path, tmp_path: Path) -> None:
    cases = refused_cases()

    def one(idx: int) -> dict[str, Any]:
        load_csv, tariff_csv, gen_csv, params, _ = cases[idx]
        return run_cli(
            engine_python,
            tmp_path / str(idx),
            load_csv=load_csv,
            tariff_csv=tariff_csv,
            generation_csv=gen_csv,
            **params,
        )

    with ThreadPoolExecutor(3) as pool:
        outputs = list(pool.map(one, range(len(cases))))
    assert [o["status"] for o in outputs] == ["failed"] * len(cases)
    for output, (*_, expected) in zip(outputs, cases, strict=True):
        assert expected in output["error"]["message"]


def test_high_cycling_warns_and_bad_json_pointer_is_refused(
    engine_python: Path, tmp_path: Path
) -> None:
    # Two peak/off-peak swings per day -> ~591 equivalent full cycles/year (> 500 warning).
    load = repeating_day([20.0] * 24)
    rates = repeating_day([0.10] * 6 + [0.30] * 6 + [0.10] * 6 + [0.30] * 6)
    output = run_cli(
        engine_python,
        tmp_path / "cycles",
        load_csv=csv_series("load_kw", load),
        tariff_csv=csv_series("rate_per_kwh", rates),
        battery_energy_kwh=100.0,
        battery_power_kw=40.0,
        charge_efficiency=0.9,
        discharge_efficiency=0.9,
    )
    assert output["status"] == "succeeded", output.get("error")
    assert output["normalized_result"]["equivalent_full_cycles"] > 500
    assert any("equivalent full cycles" in w for w in output["warnings"])

    # Bad JSON pointer fails cleanly with a clear error message.
    bad_dir = tmp_path / "bad_pointer"
    bad_dir.mkdir()
    (bad_dir / "gen.json").write_text(json.dumps({"other": [1.0] * HOURS}), encoding="utf-8")
    bad_out = run_cli(
        engine_python,
        bad_dir,
        load_csv=csv_series("load_kw", [10.0] * HOURS),
        tariff_csv=csv_series("rate_per_kwh", [0.10] * HOURS),
        generation_profile=str(bad_dir / "gen.json"),
        generation_pointer="/generation_kw",
    )
    assert bad_out["status"] == "failed"
    assert "names nothing" in bad_out["error"]["message"]


def _noisy_site(seed: int = 1) -> tuple[list[float], list[float]]:
    rng = random.Random(seed)
    load = [rng.uniform(10.0, 40.0) for _ in range(HOURS)]
    solar = [
        max(0.0, math.sin(((t % 24) - 6) * math.pi / 12)) * rng.uniform(60.0, 150.0)
        for t in range(HOURS)
    ]
    return load, solar


def test_tie_breakers_prevent_simultaneous_cycling_and_prefer_free_solar(
    engine_python: Path, tmp_path: Path
) -> None:
    load, solar = _noisy_site(1)
    load_csv = csv_series("load_kw", load)
    solar_csv = csv_series("generation_kw", solar)
    tou_with_free = repeating_day([0.10] * 10 + [0.0] * 4 + [0.10] * 3 + [0.30] * 4 + [0.10] * 3)

    jobs: list[tuple[str, dict[str, Any]]] = [
        (
            "r1",
            {
                "load_csv": load_csv,
                "tariff_csv": csv_series("rate_per_kwh", [0.10] * HOURS),
                "generation_csv": solar_csv,
                "battery_energy_kwh": 100.0,
                "battery_power_kw": 50.0,
                "allow_grid_charging": False,
            },
        ),
        (
            "r2_zero",
            {
                "load_csv": load_csv,
                "tariff_csv": csv_series("rate_per_kwh", [0.0] * HOURS),
                "generation_csv": solar_csv,
                "battery_energy_kwh": 100.0,
                "battery_power_kw": 50.0,
            },
        ),
        (
            "r2_mixed",
            {
                "load_csv": load_csv,
                "tariff_csv": csv_series("rate_per_kwh", tou_with_free),
                "generation_csv": solar_csv,
                "battery_energy_kwh": 100.0,
                "battery_power_kw": 50.0,
            },
        ),
        (
            "r5",
            {
                "load_csv": csv_series("load_kw", [15.0] * HOURS),
                "tariff_csv": csv_series("rate_per_kwh", [0.10] * HOURS),
                "battery_energy_kwh": 100.0,
                "battery_power_kw": 50.0,
                "charge_efficiency": 1.0,
                "discharge_efficiency": 1.0,
            },
        ),
    ]

    def _one(item: tuple[str, dict[str, Any]]) -> tuple[str, dict[str, Any]]:
        name, kwargs = item
        return name, run_cli(engine_python, tmp_path / name, **kwargs)

    with ThreadPoolExecutor(3) as pool:
        outputs = dict(pool.map(_one, jobs))

    # R1: noisy solar, allow_grid_charging=False, zero degradation -> no simultaneous cycling
    r1 = outputs["r1"]
    assert r1["status"] == "succeeded", r1.get("error")
    assert r1["warnings"] == []
    raw_r1 = json.loads((tmp_path / "r1" / "raw_result.json").read_text("utf-8"))
    assert (
        max(
            min(c, d)
            for c, d in zip(
                raw_r1["battery_charge_kw"], raw_r1["battery_discharge_kw"], strict=True
            )
        )
        < 1e-4
    )

    # R2: zero-rate hours must consume on-site solar before importing free grid power
    r2_all_zero = outputs["r2_zero"]
    assert r2_all_zero["status"] == "succeeded", r2_all_zero.get("error")
    expected_base_imp = sum(max(ld - g, 0.0) for ld, g in zip(load, solar, strict=True))
    expected_base_cur = sum(max(g - ld, 0.0) for ld, g in zip(load, solar, strict=True))
    res_z = r2_all_zero["normalized_result"]
    assert res_z["grid_import_kwh"] == near(expected_base_imp, rel=1e-5)
    assert res_z["curtailed_kwh"] == near(expected_base_cur, rel=1e-5)
    assert res_z["battery_discharge_kwh"] == 0.0

    r2_mixed = outputs["r2_mixed"]
    assert r2_mixed["status"] == "succeeded", r2_mixed.get("error")
    raw_mixed = json.loads((tmp_path / "r2_mixed" / "raw_result.json").read_text("utf-8"))
    # Never simultaneously curtail free solar and import from grid in a zero-rate hour.
    assert (
        max(
            min(imp, cur)
            for imp, cur in zip(raw_mixed["grid_import_kw"], raw_mixed["curtailed_kw"], strict=True)
        )
        < 1e-4
    )
    baseline_self = sum(min(ld, g) for ld, g in zip(load, solar, strict=True)) / sum(solar)
    assert r2_mixed["normalized_result"]["self_consumption_ratio"] > baseline_self

    # R5: lossless battery on flat tariff stays idle (0 cycles)
    r5 = outputs["r5"]
    assert r5["status"] == "succeeded", r5.get("error")
    assert r5["normalized_result"]["equivalent_full_cycles"] == 0.0


def test_infeasible_self_discharge_gives_clear_refusal(engine_python: Path, tmp_path: Path) -> None:
    # Self-discharge with no charging source (all-zero generation, grid charging off) is infeasible.
    out = run_cli(
        engine_python,
        tmp_path / "infeasible",
        load_csv=csv_series("load_kw", [10.0] * HOURS),
        tariff_csv=csv_series("rate_per_kwh", [0.10] * HOURS),
        generation_csv=csv_series("generation_kw", [0.0] * HOURS),
        battery_energy_kwh=100.0,
        battery_power_kw=20.0,
        self_discharge_per_hour=0.001,
        allow_grid_charging=False,
    )
    assert out["status"] == "failed"
    msg = out["error"]["message"]
    assert "self_discharge_per_hour" in msg
    assert "min_soc_fraction" in msg
