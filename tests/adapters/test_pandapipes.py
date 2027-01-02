"""The pandapipes gas_conversion adapter on the real engine, built from its own hash-pinned lock."""

import json
import math
import subprocess
from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hub.loader import load_adapter, schema_error, spec_schema
from hub.runner import Runner, adapter_python
from hub.staging import with_defaults

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "adapters" / "pandapipes"
INPUT = json.loads((ADAPTER / "schemas" / "gas_conversion.input.json").read_text("utf-8"))
RESULT = json.loads((ADAPTER / "schemas" / "gas_conversion.result.json").read_text("utf-8"))
JUNCTIONS = "junction,demand_mw_th\n"
PIPES = "pipe,from_junction,to_junction,length_km,diameter_mm,roughness_mm\n"
P_ATM_BAR = 1.01325
T_NORM_K = 273.15


@pytest.fixture(scope="session")
def engine_python(data_root: Path) -> Path:
    return adapter_python(load_adapter(ADAPTER), data_root)


def run(
    python: Path,
    folder: Path,
    junctions: str,
    pipes: str,
    **changes: Any,
) -> dict[str, Any]:
    """Run the adapter CLI on CSV rows and validate its envelope and result schema."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "junctions.csv").write_text(JUNCTIONS + junctions, encoding="utf-8")
    (folder / "pipes.csv").write_text(PIPES + pipes, encoding="utf-8")
    inputs: dict[str, Any] = {
        "supply_junction": "src",
        "supply_pressure_barg": 16.0,
        "min_pressure_barg": 10.0,
    } | changes
    inputs |= {name: str(folder / f"{name}.csv") for name in ("junctions", "pipes")}
    assert schema_error(INPUT, inputs) is None, f"test input schema error: {inputs}"
    (folder / "input.json").write_text(json.dumps(with_defaults(INPUT, inputs)), encoding="utf-8")
    args = ["run", "--run-type", "gas_conversion", "--input", "input.json", "--out", str(folder)]
    proc = subprocess.run(
        [str(python), "-I", "-m", "gta_pandapipes", *args],
        cwd=folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    output: dict[str, Any] = json.loads(proc.stdout)
    assert schema_error(spec_schema("run-output"), output) is None, output
    if output["status"] == "succeeded":
        assert schema_error(RESULT, output["normalized_result"]) is None, output[
            "normalized_result"
        ]
    return output


def _colebrook(reynolds: float, k_over_d: float) -> float:
    """Solve 1/sqrt(f) = -2*log10(k/(3.71*D) + 2.51/(Re*sqrt(f))) by fixed-point iteration."""
    f = 0.02
    for _ in range(40):
        rhs = -2.0 * math.log10(k_over_d / 3.71 + 2.51 / (reynolds * math.sqrt(f)))
        f = 1.0 / (rhs * rhs)
    return f


def _closed_form_single_pipe(
    *,
    demand_mw_th: float,
    p_in_barg: float,
    temp_c: float,
    length_km: float,
    diameter_mm: float,
    roughness_mm: float,
    lhv_mj_kg: float,
    rho_n: float,
    mu_pa_s: float,
    z_ratio: float,
) -> tuple[float, float, float]:
    """Independent textbook isothermal compressible Darcy-Weisbach + Colebrook-White solution.

    Returns (outlet_pressure_barg, outlet_velocity_m_s, mass_flow_kg_s).
    """
    mdot = demand_mw_th / lhv_mj_kg
    d_m = diameter_mm / 1000.0
    l_m = length_km * 1000.0
    area = math.pi * d_m * d_m / 4.0
    reynolds = mdot * d_m / (area * mu_pa_s)
    f = _colebrook(reynolds, roughness_mm / diameter_mm)
    p_in_pa = (p_in_barg + P_ATM_BAR) * 1e5
    p_n_pa = P_ATM_BAR * 1e5
    temp_k = temp_c + 273.15
    dp2 = f * (l_m / d_m) * (p_n_pa / rho_n) * (temp_k / T_NORM_K) * z_ratio * (mdot / area) ** 2
    p_out_pa = math.sqrt(p_in_pa * p_in_pa - dp2)
    rho_out = rho_n * (p_out_pa / p_n_pa) * (T_NORM_K / temp_k) / z_ratio
    v_out = mdot / (rho_out * area)
    return p_out_pa / 1e5 - P_ATM_BAR, v_out, mdot


def test_single_pipe_matches_closed_form_darcy_weisbach_for_methane_and_hydrogen(
    engine_python: Path, tmp_path: Path
) -> None:
    """Compare real pandapipes output against independent compressible Darcy-Weisbach math."""
    junctions = "src,0\nload,120\n"
    pipes = "main,src,load,25,300,0.05\n"
    output = run(
        engine_python,
        tmp_path,
        junctions,
        pipes,
        supply_pressure_barg=20.0,
        min_pressure_barg=10.0,
        max_velocity_m_s=25.0,
        gas_temperature_c=15.0,
        baseline_fluid="methane",
        target_fluid="hydrogen",
    )
    assert output["status"] == "succeeded", output.get("error")
    res = output["normalized_result"]

    # Textbook normal-state gas properties (1.01325 bar, 273.15 K) and compressibility ratio
    # Z(p)/Z_n at ~19 bar_g, 15 C: CH4 Z ~ 0.962; H2 Z ~ 1.012.
    ch4_p_out, ch4_v_out, ch4_mdot = _closed_form_single_pipe(
        demand_mw_th=120.0,
        p_in_barg=20.0,
        temp_c=15.0,
        length_km=25.0,
        diameter_mm=300.0,
        roughness_mm=0.05,
        lhv_mj_kg=50.028,
        rho_n=0.7175,
        mu_pa_s=1.08e-5,
        z_ratio=0.962,
    )
    h2_p_out, h2_v_out, h2_mdot = _closed_form_single_pipe(
        demand_mw_th=120.0,
        p_in_barg=20.0,
        temp_c=15.0,
        length_km=25.0,
        diameter_mm=300.0,
        roughness_mm=0.05,
        lhv_mj_kg=119.988,
        rho_n=0.08988,
        mu_pa_s=8.76e-6,
        z_ratio=1.012,
    )

    assert abs(res["baseline_total_mass_flow_kg_s"] - ch4_mdot) / ch4_mdot < 0.002
    assert abs(res["target_total_mass_flow_kg_s"] - h2_mdot) / h2_mdot < 0.002
    assert abs(res["baseline_min_pressure_barg"] - ch4_p_out) < 0.05
    assert abs(res["target_min_pressure_barg"] - h2_p_out) < 0.08
    ch4_dp = 20.0 - ch4_p_out
    h2_dp = 20.0 - h2_p_out
    assert abs(res["baseline_max_pressure_drop_bar"] - ch4_dp) / ch4_dp < 0.03
    assert abs(res["target_max_pressure_drop_bar"] - h2_dp) / h2_dp < 0.03
    assert abs(res["baseline_max_velocity_m_s"] - ch4_v_out) / ch4_v_out < 0.02
    assert abs(res["target_max_velocity_m_s"] - h2_v_out) / h2_v_out < 0.02
    # Hydrogen volumetric flow is >3x methane at equal MW_th, and velocity expands at the outlet.
    assert 3.2 < res["velocity_ratio"] < 3.8
    raw = json.loads((tmp_path / "raw_result.json").read_text("utf-8"))
    h2_pipe = raw["target"]["pipes"][0]
    assert abs(h2_pipe["v_to_m_per_s"]) > abs(h2_pipe["v_from_m_per_s"])
    assert math.isclose(res["target_max_velocity_m_s"], abs(h2_pipe["v_to_m_per_s"]), rel_tol=1e-4)

    # Reversing the pipe direction flips mdot_from sign while giving identical hydraulics (R3).
    rev = run(
        engine_python,
        tmp_path / "reversed",
        junctions,
        "main,load,src,25,300,0.05\n",
        supply_pressure_barg=20.0,
        min_pressure_barg=10.0,
        max_velocity_m_s=25.0,
        gas_temperature_c=15.0,
        baseline_fluid="methane",
        target_fluid="hydrogen",
    )
    assert rev["status"] == "succeeded", rev.get("error")
    rev_res = rev["normalized_result"]
    assert math.isclose(rev_res["baseline_min_pressure_barg"], res["baseline_min_pressure_barg"])
    assert math.isclose(rev_res["target_min_pressure_barg"], res["target_min_pressure_barg"])
    assert math.isclose(rev_res["baseline_max_velocity_m_s"], res["baseline_max_velocity_m_s"])
    assert math.isclose(rev_res["target_max_velocity_m_s"], res["target_max_velocity_m_s"])
    rev_raw = json.loads((tmp_path / "reversed" / "raw_result.json").read_text("utf-8"))
    assert rev_raw["baseline"]["pipes"][0]["mdot_from_kg_per_s"] < 0
    assert rev_raw["target"]["pipes"][0]["mdot_from_kg_per_s"] < 0


def test_colebrook_solves_symmetric_loops_and_near_stagnant_leaves(
    engine_python: Path, tmp_path: Path
) -> None:
    """Near-stagnant pipes (Re < 2300) use laminar 64/Re instead of failing Colebrook (R1)."""
    sym = run(
        engine_python,
        tmp_path / "symmetric_loop",
        "src,0\na,30\nb,30\n",
        "p1,src,a,10,250,0.05\np2,src,b,10,250,0.05\ntie,a,b,5,200,0.05\n",
        supply_pressure_barg=16.0,
        min_pressure_barg=10.0,
        max_velocity_m_s=20.0,
    )
    assert sym["status"] == "succeeded", sym.get("error")
    sym_res = sym["normalized_result"]
    assert sym_res["baseline_within_limits"] is True
    assert sym_res["target_converged"] is True
    assert sym_res["conversion_feasible"] is True
    assert sym_res["target_min_pressure_barg"] > 15.0

    leaf = run(
        engine_python,
        tmp_path / "tiny_leaf",
        "src,0\na,50\nb,0.00005\n",
        "p1,src,a,10,250,0.05\nq,a,b,1,100,0.05\n",
        supply_pressure_barg=16.0,
        min_pressure_barg=10.0,
        max_velocity_m_s=20.0,
    )
    assert leaf["status"] == "succeeded", leaf.get("error")
    leaf_res = leaf["normalized_result"]
    assert leaf_res["baseline_within_limits"] is True
    assert leaf_res["target_converged"] is True
    assert leaf_res["conversion_feasible"] is True
    assert leaf_res["target_velocity_violations"] == 0
    assert leaf_res["target_pressure_violations"] == 0

    # Smooth laminar-to-turbulent blend (2300 < Re < 4000) prevents transition oscillation (F1).
    trans = run(
        engine_python,
        tmp_path / "transition_parallel",
        "src,0\nload,34\n",
        "big,src,load,10,300,0.05\nsmall,src,load,10,25,0.05\n",
        supply_pressure_barg=16.0,
        min_pressure_barg=10.0,
        max_velocity_m_s=20.0,
    )
    assert trans["status"] == "succeeded", trans.get("error")
    assert trans["normalized_result"]["target_converged"] is True
    assert trans["normalized_result"]["conversion_feasible"] is True

    # Very small positive total demand (50 W) keeps positive mass-flow fields > 0 in schema (F2).
    tiny = run(
        engine_python,
        tmp_path / "tiny_total",
        "src,0\nload,0.00005\n",
        "p1,src,load,1,100,0.05\n",
        supply_pressure_barg=16.0,
        min_pressure_barg=10.0,
        max_velocity_m_s=20.0,
    )
    assert tiny["status"] == "succeeded", tiny.get("error")
    assert tiny["normalized_result"]["target_total_mass_flow_kg_s"] > 0


def test_looped_and_parallel_network_conserves_mass_and_splits_symmetrically(
    engine_python: Path, tmp_path: Path
) -> None:
    """Symmetric parallel pipes split flow 50/50, and looped junctions conserve mass."""
    junctions = "src,0\nj1,30\nj2,50\n"
    pipes = (
        "p_a,src,j1,10,250,0.05\n"
        "p_b,src,j1,10,250,0.05\n"
        "p_c,src,j2,12,250,0.05\n"
        "p_tie,j1,j2,8,200,0.05\n"
    )
    output = run(
        engine_python,
        tmp_path,
        junctions,
        pipes,
        supply_pressure_barg=20.0,
        min_pressure_barg=12.0,
        max_velocity_m_s=25.0,
    )
    assert output["status"] == "succeeded", output.get("error")
    raw = json.loads((tmp_path / "raw_result.json").read_text("utf-8"))

    for case_key in ("baseline", "target"):
        case = raw[case_key]
        pipes_by_name = {p["pipe"]: p for p in case["pipes"]}
        assert math.isclose(
            pipes_by_name["p_a"]["mdot_from_kg_per_s"],
            pipes_by_name["p_b"]["mdot_from_kg_per_s"],
            rel_tol=1e-6,
        )
        assert math.isclose(
            pipes_by_name["p_a"]["max_velocity_m_s"],
            pipes_by_name["p_b"]["max_velocity_m_s"],
            rel_tol=1e-6,
        )
        # Kirchhoff mass balance at every downstream junction: net inflow == junction demand_mdot.
        inflow: dict[str, float] = {j["junction"]: 0.0 for j in case["junctions"]}
        for p in case["pipes"]:
            # pandapipes sign convention: mdot_from and mdot_to are positive leaving each junction.
            inflow[p["from_junction"]] -= p["mdot_from_kg_per_s"]
            inflow[p["to_junction"]] -= p["mdot_to_kg_per_s"]
        for j in case["junctions"]:
            if j["junction"] == "src":
                continue
            assert math.isclose(inflow[j["junction"]], j["demand_mdot_kg_per_s"], abs_tol=1e-5)


def test_hydrogen_conversion_flags_bottleneck_pipes_and_low_pressure_junctions(
    engine_python: Path, tmp_path: Path
) -> None:
    """Natural gas passes limits while 100% hydrogen breaches velocity and pressure limits."""
    junctions = "src,0\nmid,40\nend,40\n"
    pipes = "feeder,src,mid,15,250,0.05\nbranch,mid,end,15,200,0.05\n"
    output = run(
        engine_python,
        tmp_path,
        junctions,
        pipes,
        supply_pressure_barg=16.0,
        min_pressure_barg=15.0,
        max_velocity_m_s=8.0,
    )
    assert output["status"] == "succeeded", output.get("error")
    res = output["normalized_result"]

    assert res["baseline_within_limits"] is True
    assert res["target_converged"] is True
    assert res["target_within_limits"] is False
    assert res["conversion_feasible"] is False
    assert res["target_velocity_violations"] == 2
    assert len(res["bottleneck_pipes"]) == 2
    assert [p["pipe"] for p in res["bottleneck_pipes"]] == ["feeder", "branch"]
    # Bottleneck pipes sorted by peak target velocity descending.
    vels = [p["max_velocity_m_s"] for p in res["bottleneck_pipes"]]
    assert vels == sorted(vels, reverse=True)
    assert all(p["max_velocity_m_s"] > 8.0 for p in res["bottleneck_pipes"])
    assert res["target_pressure_violations"] == 1
    assert [j["junction"] for j in res["low_pressure_junctions"]] == ["end"]
    assert res["low_pressure_junctions"][0]["pressure_barg"] < 15.0


def test_target_pressure_collapse_returns_structured_infeasible_result(
    engine_python: Path, tmp_path: Path
) -> None:
    """When baseline succeeds but target collapses to vacuum / fails to converge, report cleanly."""
    junctions = "src,0\nload,35\n"
    pipes = "thin,src,load,30,150,0.1\n"
    output = run(
        engine_python,
        tmp_path,
        junctions,
        pipes,
        supply_pressure_barg=10.0,
        min_pressure_barg=2.0,
        max_velocity_m_s=40.0,
    )
    assert output["status"] == "succeeded", output.get("error")
    res = output["normalized_result"]

    assert res["baseline_min_pressure_barg"] > 0
    assert res["target_converged"] is False
    assert res["target_within_limits"] is False
    assert res["conversion_feasible"] is False
    assert res["target_min_pressure_barg"] is None
    assert res["target_max_pressure_drop_bar"] is None
    assert res["target_max_velocity_m_s"] is None
    assert res["velocity_ratio"] is None
    assert res["pressure_drop_ratio"] is None
    assert res["target_velocity_violations"] is None
    assert res["target_pressure_violations"] is None
    assert res["bottleneck_pipes"] == []
    assert res["low_pressure_junctions"] == []
    assert any("did not converge" in w for w in output["warnings"])
    assert not any(
        "hydraulically infeasible without network reinforcement" in w for w in output["warnings"]
    )

    # Target-side sub-atmospheric collapse guard (R2): baseline passes, target collapses < 0 bar_g.
    collapsed = run(
        engine_python,
        tmp_path / "target_collapse",
        "src,0\nload,1.1\n",
        "p1,src,load,5,100,0.05\n",
        supply_pressure_barg=0.1,
        min_pressure_barg=0.02,
        max_velocity_m_s=40.0,
    )
    assert collapsed["status"] == "succeeded", collapsed.get("error")
    c_res = collapsed["normalized_result"]
    assert c_res["baseline_within_limits"] is True
    assert c_res["target_converged"] is False
    assert c_res["conversion_feasible"] is False
    assert c_res["target_velocity_violations"] is None
    assert c_res["target_pressure_violations"] is None
    assert any("collapsed" in w and "hydraulically infeasible" in w for w in collapsed["warnings"])


def test_nikuradse_friction_and_reverse_fluid_switch_and_warnings(
    engine_python: Path, tmp_path: Path
) -> None:
    """Exercise nikuradse vs colebrook, reverse conversion fixing a limit, and warning triggers."""
    junctions = "src,5\nload,80\n"
    pipes = "p1,src,load,10,200,0.05\n"
    cole = run(
        engine_python,
        tmp_path / "cole",
        junctions,
        pipes,
        supply_pressure_barg=85.0,
        min_pressure_barg=60.0,
        max_velocity_m_s=20.0,
        friction_model="colebrook",
    )
    nik = run(
        engine_python,
        tmp_path / "nik",
        junctions,
        pipes,
        supply_pressure_barg=85.0,
        min_pressure_barg=60.0,
        max_velocity_m_s=20.0,
        friction_model="nikuradse",
    )
    assert cole["status"] == "succeeded" and nik["status"] == "succeeded"
    # Nikuradse is the high-Re asymptote, so its friction drop stays below Colebrook.
    assert (
        nik["normalized_result"]["baseline_max_pressure_drop_bar"]
        < cole["normalized_result"]["baseline_max_pressure_drop_bar"]
    )
    # Supply > 80 bar_g and local demand on supply_junction both trigger warnings.
    assert any("80 bar_g" in w for w in cole["warnings"])
    assert any("supply_junction" in w for w in cole["warnings"])

    # Reverse switch (lgas -> hgas) where baseline breaches velocity limit but target passes.
    rev = run(
        engine_python,
        tmp_path / "rev",
        "src,0\nload,120\n",
        "p1,src,load,5,200,0.05\n",
        supply_pressure_barg=16.0,
        min_pressure_barg=10.0,
        max_velocity_m_s=7.5,
        baseline_fluid="lgas",
        target_fluid="hgas",
    )
    assert rev["status"] == "succeeded", rev.get("error")
    assert rev["normalized_result"]["baseline_within_limits"] is False
    assert rev["normalized_result"]["target_within_limits"] is True
    assert rev["normalized_result"]["conversion_feasible"] is True
    assert rev["normalized_result"]["velocity_ratio"] < 1.0
    assert any("Baseline fluid" in w for w in rev["warnings"])

    # High velocity (> 100 m/s) triggers the isothermal low-Mach warning.
    fast = run(
        engine_python,
        tmp_path / "fast",
        "src,0\nload,140\n",
        "p1,src,load,0.2,100,0.001\n",
        supply_pressure_barg=16.0,
        min_pressure_barg=2.0,
        max_velocity_m_s=20.0,
    )
    assert fast["status"] == "succeeded", fast.get("error")
    assert fast["normalized_result"]["target_max_velocity_m_s"] > 100.0
    assert any("100 m/s" in w for w in fast["warnings"])

    # Tiny caller limit and 80.0 bar_g boundary stay schema-valid and warn cleanly (R5, R6).
    edge = run(
        engine_python,
        tmp_path / "edge_limits",
        "src,0\nload,20\n",
        "p1,src,load,5,200,0.05\n",
        supply_pressure_barg=80.0,
        min_pressure_barg=60.0,
        max_velocity_m_s=0.00001,
    )
    assert edge["status"] == "succeeded", edge.get("error")
    assert edge["normalized_result"]["max_velocity_m_s"] == 0.00001
    assert any("80 bar_g" in w and "linear compressibility" in w for w in edge["warnings"])


GOOD_J = "src,0\nload,20\n"
GOOD_P = "p1,src,load,5,200,0.05\n"

REFUSED: list[tuple[str, str, dict[str, Any], str]] = [
    ("src,0\nload,20\nisland,5\n", GOOD_P, {}, "not connected to supply_junction"),
    (GOOD_J, GOOD_P, {"supply_junction": "missing"}, "supply_junction"),
    ("src,0\nsrc,10\n", GOOD_P, {}, "needs its own junction name"),
    (GOOD_J, f"{GOOD_P}p1,src,load,5,200,0.05\n", {}, "needs its own pipe name"),
    (GOOD_J, "p1,src,src,5,200,0.05\n", {}, "from_junction and to_junction must be two"),
    (GOOD_J, "p1,src,ghost,5,200,0.05\n", {}, "from_junction and to_junction must be two"),
    ("src,0\nload,1,000\n", GOOD_P, {}, "more values than columns"),
    ("src,0\nload\n", GOOD_P, {}, "missing values"),
    ("src,0\nload,-5\n", GOOD_P, {}, "must be at least 0"),
    ("src,0\nload,nan\n", GOOD_P, {}, "must be finite"),
    ("src,10\nload,0\n", GOOD_P, {}, "downstream thermal demand must be above 0"),
    (GOOD_J, "p1,src,load,0,200,0.05\n", {}, "length_km must be above 0"),
    (GOOD_J, "p1,src,load,5,0,0.05\n", {}, "diameter_mm must be above 0"),
    (GOOD_J, "p1,src,load,5,200,-0.01\n", {}, "roughness_mm must be above 0"),
    (GOOD_J, "p1,src,load,5,200,50\n", {}, "roughness_mm must be below"),
    (GOOD_J, "p1,src,load,5,200,0\n", {}, "roughness_mm must be above 0"),
    (GOOD_J, "", {}, "pipes needs 1 to 1000 rows"),
    ("src,10\n", GOOD_P, {}, "junctions needs 2 to 1000 rows"),
    (
        GOOD_J,
        GOOD_P,
        {"supply_pressure_barg": 10.0, "min_pressure_barg": 10.0},
        "min_pressure_barg must be below supply_pressure_barg",
    ),
    (
        GOOD_J,
        GOOD_P,
        {"baseline_fluid": "hgas", "target_fluid": "hgas"},
        "target_fluid must differ from baseline_fluid",
    ),
    ("src,0\nload,5000\n", "p1,src,load,50,100,0.1\n", {}, "above supply"),
    (
        "src,0\nload,3\n",
        "p1,src,load,5,100,0.05\n",
        {"supply_pressure_barg": 0.1, "min_pressure_barg": 0.05},
        "collapsed",
    ),
]


@pytest.fixture(scope="module")
def refusals(
    engine_python: Path, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[list[Future[dict[str, Any]]]]:
    """Run refusal cases in parallel (3 workers) since pandapipes startup dominates runtime."""
    with ThreadPoolExecutor(3) as pool:
        yield [
            pool.submit(
                run, engine_python, tmp_path_factory.mktemp("gas"), j_rows, p_rows, **changes
            )
            for j_rows, p_rows, changes, _ in REFUSED
        ]


@pytest.mark.parametrize("case", range(len(REFUSED)), ids=[msg for *_, msg in REFUSED])
def test_bad_networks_and_inputs_are_refused(
    refusals: list[Future[dict[str, Any]]], case: int
) -> None:
    output = refusals[case].result()
    assert output["status"] == "failed", output
    assert REFUSED[case][3] in output["error"]["message"]


def test_wrong_csv_headers_are_refused(engine_python: Path, tmp_path: Path) -> None:
    (tmp_path / "junctions.csv").write_text("name,mw\nsrc,0\nload,10\n", encoding="utf-8")
    (tmp_path / "pipes.csv").write_text(PIPES + GOOD_P, encoding="utf-8")
    inputs = {
        "junctions": str(tmp_path / "junctions.csv"),
        "pipes": str(tmp_path / "pipes.csv"),
        "supply_junction": "src",
        "supply_pressure_barg": 16.0,
        "min_pressure_barg": 10.0,
    }
    (tmp_path / "input.json").write_text(json.dumps(with_defaults(INPUT, inputs)), encoding="utf-8")
    args = ["run", "--run-type", "gas_conversion", "--input", "input.json", "--out", str(tmp_path)]
    proc = subprocess.run(
        [str(engine_python), "-I", "-m", "gta_pandapipes", *args],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    output = json.loads(proc.stdout)
    assert output["status"] == "failed"
    assert "junctions needs the columns" in output["error"]["message"]


def test_hub_runner_executes_gas_conversion_end_to_end(data_root: Path, tmp_path: Path) -> None:
    """Run through hub.runner.Runner and check the Evidence record and staged files."""
    inputs_dir = tmp_path / "inputs"
    inputs_dir.mkdir()
    (inputs_dir / "junctions.csv").write_text(JUNCTIONS + "src,0\nj1,25\n", encoding="utf-8")
    (inputs_dir / "pipes.csv").write_text(PIPES + "p1,src,j1,5,250,0.05\n", encoding="utf-8")
    inputs = {
        "junctions": "junctions.csv",
        "pipes": "pipes.csv",
        "supply_junction": "src",
        "supply_pressure_barg": 16.0,
        "min_pressure_barg": 10.0,
        "max_velocity_m_s": 25.0,
    }
    runner = Runner(data_root, inputs_dir)
    record = runner.wait(runner.start(load_adapter(ADAPTER), "gas_conversion", inputs)).evidence

    assert record["activity"]["status"] == "succeeded", record["activity"].get("error")
    assert record["activity"]["engine"] == {"name": "pandapipes", "version": "0.18.0"}
    assert [used["role"] for used in record["used"]][1:] == ["junctions", "pipes"]
    assert record["entity"]["normalized_result"]["conversion_feasible"] is True
    assert record["assumptions"]
