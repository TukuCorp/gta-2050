"""Steady-state gas pipeline conversion analysis using pandapipes."""

from __future__ import annotations

import csv
import math
from collections import deque
from dataclasses import dataclass
from importlib.metadata import version as package_version
from pathlib import Path
from typing import Any

import pandapipes as _pandapipes  # pyright: ignore[reportMissingImports]

# pandapipes lacks type stubs; Any keeps strict pyright checking at this one boundary.
ENGINE: Any = _pandapipes  # pyright: ignore[reportUnknownVariableType]

VERSION = package_version("pandapipes")
SUPPORTED_FLUIDS = ("hgas", "lgas", "methane", "hydrogen")
FRICTION_MODELS = ("colebrook", "nikuradse")
JUNCTION_COLUMNS = ["junction", "demand_mw_th"]
PIPE_COLUMNS = [
    "pipe",
    "from_junction",
    "to_junction",
    "length_km",
    "diameter_mm",
    "roughness_mm",
]
MIN_JUNCTIONS = 2
MAX_JUNCTIONS = 1000
MIN_PIPES = 1
MAX_PIPES = 1000
MAX_RELATIVE_ROUGHNESS = 0.2
# 1e-4 bar_g (~10 Pa gauge) avoids vacuum collapse and guarantees positive rounded gauge pressures.
MIN_GAUGE_PRESSURE_BARG = 1e-4
HIGH_PRESSURE_WARN_BARG = 80.0
HIGH_VELOCITY_WARN_M_S = 100.0
MAX_LISTED_VIOLATIONS = 20
MAX_ITERATIONS = 50
LAMINAR_RE_LIMIT = 2300.0
TURBULENT_RE_LIMIT = 4000.0
KWH_TO_MJ = 3.6
KELVIN_OFFSET = 273.15

ASSUMPTIONS = [
    "Steady-state isothermal compressible pipe flow at uniform gas_temperature_c and zero "
    "elevation change (no linepack storage or Joule-Thomson cooling); pandapipes uses a "
    "temperature-independent linear compressibility correlation Z(p).",
    "Under friction_model='colebrook', laminar pipes (Re <= 2300) use Hagen-Poiseuille 64/Re, "
    "transitional pipes (2300 < Re < 4000) use a C1 cubic smoothstep blend into Colebrook-White, "
    "and turbulent pipes (Re >= 4000) use pandapipes implicit Colebrook-White.",
    "Thermal demands (MW_th) are converted to junction mass flows (kg/s) on a lower heating "
    "value (LHV) basis using pandapipes built-in fluid properties.",
    "All pressures are gauge pressures (bar_g above 1.01325 bar atmospheric) with "
    "supply_junction held at supply_pressure_barg.",
    "Pipe velocity limits are checked against peak pipe-end velocity max(|v_from|, |v_to|) "
    "because compressible gas accelerates toward the lower-pressure end.",
    "Pure built-in fluids only (hgas, lgas, methane, hydrogen); compressors, regulators, "
    "valves, gas blends, steel hydrogen embrittlement, and seal leakage are excluded.",
]


class _ColebrookWithLaminar:
    """Hagen-Poiseuille 64/Re (Re<=2300), C1 cubic blend (2300..4000), Colebrook (Re>=4000)."""

    def __init__(self) -> None:
        self._turbulent: Any = ENGINE.Colebrook()

    def compute_lambda_and_dlambda_dre(self, k_over_d: Any, re: Any) -> tuple[Any, Any]:
        lam = 64.0 / re
        der = -64.0 / (re * re)
        above_lam = re > LAMINAR_RE_LIMIT
        if not above_lam.any():
            return lam, der
        lam_t, der_t = self._turbulent.compute_lambda_and_dlambda_dre(
            k_over_d[above_lam], re[above_lam]
        )
        re_hi = re[above_lam]
        lam_l = lam[above_lam]
        der_l = der[above_lam]
        span = TURBULENT_RE_LIMIT - LAMINAR_RE_LIMIT
        blend = re_hi < TURBULENT_RE_LIMIT
        if blend.any():
            u = (re_hi[blend] - LAMINAR_RE_LIMIT) / span
            w = u * u * (3.0 - 2.0 * u)
            dw_dre = 6.0 * u * (1.0 - u) / span
            diff_lam = lam_t[blend] - lam_l[blend]
            lam_t[blend] = lam_l[blend] + w * diff_lam
            der_t[blend] = der_l[blend] + w * (der_t[blend] - der_l[blend]) + dw_dre * diff_lam
        lam[above_lam] = lam_t
        der[above_lam] = der_t
        return lam, der


@dataclass(frozen=True)
class _Junction:
    name: str
    demand_mw_th: float


@dataclass(frozen=True)
class _Pipe:
    name: str
    from_junction: str
    to_junction: str
    length_km: float
    diameter_mm: float
    roughness_mm: float


@dataclass(frozen=True)
class _Inputs:
    junctions: tuple[_Junction, ...]
    pipes: tuple[_Pipe, ...]
    supply_junction: str
    supply_pressure_barg: float
    min_pressure_barg: float
    max_velocity_m_s: float
    gas_temperature_c: float
    baseline_fluid: str
    target_fluid: str
    friction_model: str


@dataclass(frozen=True)
class _FluidResult:
    fluid: str
    lhv_mj_per_kg: float
    total_mass_flow_kg_s: float
    converged: bool
    failure_reason: str | None
    min_pressure_barg: float | None
    max_pressure_drop_bar: float | None
    max_velocity_m_s: float | None
    junction_pressures: dict[str, float]
    pipe_velocities: dict[str, float]
    junction_rows: list[dict[str, Any]]
    pipe_rows: list[dict[str, Any]]


def _finite_number(raw: dict[str, Any], key: str, *, default: float | None = None) -> float:
    val = raw.get(key, default)
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{key} must be a finite number")
    num = float(val)
    if not math.isfinite(num):
        raise ValueError(f"{key} must be finite")
    return num


def _load_csv(path: str, field: str, columns: list[str]) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames != columns:
            raise ValueError(f"{field} needs the columns {', '.join(columns)}, in this order")
        rows = list(reader)
    for row in rows:
        if None in row:
            raise ValueError(f"a row in {field} has more values than columns")
        if any(value is None for value in row.values()):
            raise ValueError(f"a row in {field} has missing values")
    key_col = columns[0]
    names = [row[key_col] for row in rows]
    if any(not name.strip() or name != name.strip() for name in names) or len(set(names)) != len(
        names
    ):
        raise ValueError(f"every row in {field} needs its own {key_col} name")
    return rows


def _csv_number(row: dict[str, str], col: str, name: str, *, positive: bool) -> float:
    try:
        value = float(row[col])
    except (TypeError, ValueError):
        raise ValueError(f"{name}: {col} must be a number") from None
    if not math.isfinite(value):
        raise ValueError(f"{name}: {col} must be finite")
    if positive and value <= 0:
        raise ValueError(f"{name}: {col} must be above 0")
    if not positive and value < 0:
        raise ValueError(f"{name}: {col} must be at least 0")
    return value


def _check_connectivity(
    junctions: list[_Junction], pipes: list[_Pipe], supply_junction: str
) -> None:
    adj: dict[str, list[str]] = {j.name: [] for j in junctions}
    for pipe in pipes:
        adj[pipe.from_junction].append(pipe.to_junction)
        adj[pipe.to_junction].append(pipe.from_junction)
    visited = {supply_junction}
    queue = deque([supply_junction])
    while queue:
        node = queue.popleft()
        for neighbor in adj[node]:
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    if len(visited) != len(junctions):
        unreachable = [j.name for j in junctions if j.name not in visited]
        listed = ", ".join(unreachable[:10])
        raise ValueError(
            f"junctions not connected to supply_junction {supply_junction!r}: {listed}"
        )


def _parse_inputs(raw: dict[str, Any]) -> _Inputs:
    supply_junction = str(raw["supply_junction"])
    supply_pressure_barg = _finite_number(raw, "supply_pressure_barg")
    min_pressure_barg = _finite_number(raw, "min_pressure_barg")
    max_velocity_m_s = _finite_number(raw, "max_velocity_m_s", default=20.0)
    gas_temperature_c = _finite_number(raw, "gas_temperature_c", default=15.0)
    baseline_fluid = str(raw.get("baseline_fluid", "hgas"))
    target_fluid = str(raw.get("target_fluid", "hydrogen"))
    friction_model = str(raw.get("friction_model", "colebrook"))

    if not 0 < supply_pressure_barg <= 100:
        raise ValueError("supply_pressure_barg must be in (0, 100]")
    if not 0 < min_pressure_barg <= 100:
        raise ValueError("min_pressure_barg must be in (0, 100]")
    if min_pressure_barg >= supply_pressure_barg:
        raise ValueError("min_pressure_barg must be below supply_pressure_barg")
    if not 0 < max_velocity_m_s <= 100:
        raise ValueError("max_velocity_m_s must be in (0, 100]")
    if not -10 <= gas_temperature_c <= 60:
        raise ValueError("gas_temperature_c must be in [-10, 60]")
    if baseline_fluid not in SUPPORTED_FLUIDS:
        raise ValueError(f"unsupported baseline_fluid: {baseline_fluid}")
    if target_fluid not in SUPPORTED_FLUIDS:
        raise ValueError(f"unsupported target_fluid: {target_fluid}")
    if baseline_fluid == target_fluid:
        raise ValueError("target_fluid must differ from baseline_fluid")
    if friction_model not in FRICTION_MODELS:
        raise ValueError(f"unsupported friction_model: {friction_model}")

    j_rows = _load_csv(str(raw["junctions"]), "junctions", JUNCTION_COLUMNS)
    if not MIN_JUNCTIONS <= len(j_rows) <= MAX_JUNCTIONS:
        raise ValueError(
            f"junctions needs {MIN_JUNCTIONS} to {MAX_JUNCTIONS} rows, got {len(j_rows)}"
        )
    p_rows = _load_csv(str(raw["pipes"]), "pipes", PIPE_COLUMNS)
    if not MIN_PIPES <= len(p_rows) <= MAX_PIPES:
        raise ValueError(f"pipes needs {MIN_PIPES} to {MAX_PIPES} rows, got {len(p_rows)}")

    junctions = [
        _Junction(
            name=row["junction"],
            demand_mw_th=_csv_number(row, "demand_mw_th", row["junction"], positive=False),
        )
        for row in j_rows
    ]
    junction_names = {j.name for j in junctions}
    if supply_junction not in junction_names:
        raise ValueError(f"supply_junction {supply_junction!r} is not in junctions")
    downstream_demand = sum(j.demand_mw_th for j in junctions if j.name != supply_junction)
    if downstream_demand <= 0:
        raise ValueError("total downstream thermal demand must be above 0 MW_th")

    pipes: list[_Pipe] = []
    for row in p_rows:
        name = row["pipe"]
        u, v = row["from_junction"], row["to_junction"]
        if u == v or u not in junction_names or v not in junction_names:
            raise ValueError(
                f"{name}: from_junction and to_junction must be two distinct junctions in junctions"
            )
        length_km = _csv_number(row, "length_km", name, positive=True)
        diameter_mm = _csv_number(row, "diameter_mm", name, positive=True)
        roughness_mm = _csv_number(row, "roughness_mm", name, positive=True)
        max_roughness = diameter_mm * MAX_RELATIVE_ROUGHNESS
        if roughness_mm >= max_roughness:
            raise ValueError(
                f"{name}: roughness_mm must be below diameter_mm / 5 ({max_roughness:.4g} mm)"
            )
        pipes.append(_Pipe(name, u, v, length_km, diameter_mm, roughness_mm))

    _check_connectivity(junctions, pipes, supply_junction)

    return _Inputs(
        junctions=tuple(junctions),
        pipes=tuple(pipes),
        supply_junction=supply_junction,
        supply_pressure_barg=supply_pressure_barg,
        min_pressure_barg=min_pressure_barg,
        max_velocity_m_s=max_velocity_m_s,
        gas_temperature_c=gas_temperature_c,
        baseline_fluid=baseline_fluid,
        target_fluid=target_fluid,
        friction_model=friction_model,
    )


def _scalar_float(value: Any) -> float:
    if hasattr(value, "__len__") and not isinstance(value, (str, bytes)):
        return float(list(value)[0])
    return float(value)


def _optional_round(value: Any, digits: int) -> float | None:
    num = float(value)
    return round(num, digits) if math.isfinite(num) else None


def _round_positive(value: float, digits: int) -> float:
    return round(value, digits) or value


def _solve_fluid(cfg: _Inputs, fluid: str) -> _FluidResult:
    temp_k = cfg.gas_temperature_c + KELVIN_OFFSET
    net = ENGINE.create_empty_network(fluid=fluid)
    lhv_kwh_per_kg = _scalar_float(net.fluid.get_property("lhv"))
    lhv_mj_per_kg = lhv_kwh_per_kg * KWH_TO_MJ
    if not math.isfinite(lhv_mj_per_kg) or lhv_mj_per_kg <= 0:
        raise ValueError(f"pandapipes returned invalid LHV for fluid {fluid!r}")

    total_demand_mw_th = sum(j.demand_mw_th for j in cfg.junctions)
    total_mass_flow = total_demand_mw_th / lhv_mj_per_kg

    j_index = {j.name: idx for idx, j in enumerate(cfg.junctions)}
    ENGINE.create_junctions(
        net,
        len(cfg.junctions),
        pn_bar=cfg.supply_pressure_barg,
        tfluid_k=temp_k,
        name=[j.name for j in cfg.junctions],
    )
    ENGINE.create_ext_grid(
        net,
        junction=j_index[cfg.supply_junction],
        p_bar=cfg.supply_pressure_barg,
        t_k=temp_k,
        name=cfg.supply_junction,
    )
    sinks = [
        (j_index[j.name], j.demand_mw_th / lhv_mj_per_kg, j.name)
        for j in cfg.junctions
        if j.demand_mw_th > 0
    ]
    if sinks:
        sink_idx, sink_mdot, sink_names = zip(*sinks, strict=True)
        ENGINE.create_sinks(
            net, junctions=list(sink_idx), mdot_kg_per_s=list(sink_mdot), name=list(sink_names)
        )
    ENGINE.create_pipes_from_parameters(
        net,
        from_junctions=[j_index[p.from_junction] for p in cfg.pipes],
        to_junctions=[j_index[p.to_junction] for p in cfg.pipes],
        length_km=[p.length_km for p in cfg.pipes],
        inner_diameter_mm=[p.diameter_mm for p in cfg.pipes],
        k_mm=[p.roughness_mm for p in cfg.pipes],
        name=[p.name for p in cfg.pipes],
    )

    def _failed(reason: str) -> _FluidResult:
        return _FluidResult(
            fluid=fluid,
            lhv_mj_per_kg=lhv_mj_per_kg,
            total_mass_flow_kg_s=total_mass_flow,
            converged=False,
            failure_reason=reason,
            min_pressure_barg=None,
            max_pressure_drop_bar=None,
            max_velocity_m_s=None,
            junction_pressures={},
            pipe_velocities={},
            junction_rows=[],
            pipe_rows=[],
        )

    friction: Any = (
        _ColebrookWithLaminar() if cfg.friction_model == "colebrook" else cfg.friction_model
    )
    try:
        ENGINE.pipeflow(
            net,
            mode="hydraulics",
            friction_model=friction,
            max_iter_hyd=MAX_ITERATIONS,
            use_numba=False,
        )
    except ENGINE.PipeflowNotConverged as exc:
        detail = str(exc).strip()
        msg = f"pipeflow did not converge ({detail})" if detail else "pipeflow did not converge"
        return _failed(msg)

    if not bool(net.converged):
        return _failed("pipeflow did not converge")

    junction_pressures: dict[str, float] = {}
    junction_rows: list[dict[str, Any]] = []
    for idx, j in enumerate(cfg.junctions):
        p_barg = float(net.res_junction.loc[idx, "p_bar"])
        if not math.isfinite(p_barg):
            return _failed(f"returned non-finite pressure at junction {j.name!r}")
        if p_barg <= MIN_GAUGE_PRESSURE_BARG:
            return _failed(
                f"collapsed to sub-atmospheric or zero gauge pressure ({p_barg:.4f} bar_g) "
                f"at junction {j.name!r}"
            )
        if p_barg > cfg.supply_pressure_barg + 1e-4:
            return _failed(
                f"returned unphysical pressure above supply ({p_barg:.4f} bar_g > "
                f"{cfg.supply_pressure_barg:g} bar_g) at junction {j.name!r}"
            )
        junction_pressures[j.name] = p_barg
        junction_rows.append(
            {
                "junction": j.name,
                "demand_mw_th": round(j.demand_mw_th, 6),
                "demand_mdot_kg_per_s": round(j.demand_mw_th / lhv_mj_per_kg, 6),
                "pressure_barg": round(p_barg, 6),
            }
        )

    pipe_velocities: dict[str, float] = {}
    pipe_rows: list[dict[str, Any]] = []
    for idx, p in enumerate(cfg.pipes):
        row = net.res_pipe.loc[idx]
        v_from = float(row["v_from_m_per_s"])
        v_to = float(row["v_to_m_per_s"])
        v_mean = float(row["v_mean_m_per_s"])
        p_from = float(row["p_from_bar"])
        p_to = float(row["p_to_bar"])
        mdot_from = float(row["mdot_from_kg_per_s"])
        mdot_to = float(row["mdot_to_kg_per_s"])
        core = (v_from, v_to, v_mean, p_from, p_to, mdot_from, mdot_to)
        if not all(math.isfinite(val) for val in core):
            return _failed(f"returned non-finite hydraulics on pipe {p.name!r}")
        if v_from * v_to < -1e-9 or (abs(mdot_from) > 1e-9 and v_from * mdot_from < -1e-9):
            return _failed(f"returned unphysical negative-density velocity on pipe {p.name!r}")
        if mdot_from * (p_from - p_to) < -1e-5 * max(1.0, abs(mdot_from)):
            return _failed(f"returned unphysical flow against pressure gradient on pipe {p.name!r}")
        peak_v = max(abs(v_from), abs(v_to))
        pipe_velocities[p.name] = peak_v
        pipe_rows.append(
            {
                "pipe": p.name,
                "from_junction": p.from_junction,
                "to_junction": p.to_junction,
                "v_from_m_per_s": round(v_from, 6),
                "v_to_m_per_s": round(v_to, 6),
                "v_mean_m_per_s": round(v_mean, 6),
                "max_velocity_m_s": round(peak_v, 6),
                "p_from_barg": round(p_from, 6),
                "p_to_barg": round(p_to, 6),
                "mdot_from_kg_per_s": round(mdot_from, 6),
                "mdot_to_kg_per_s": round(mdot_to, 6),
                "vdot_norm_m3_per_s": _optional_round(row["vdot_norm_m3_per_s"], 6),
                "reynolds": _optional_round(row["reynolds"], 2),
                "friction_factor": _optional_round(row["lambda"], 6),
                "dp_friction_loss_bar": _optional_round(row["dp_friction_loss_bar"], 6),
            }
        )

    min_p = min(junction_pressures.values())
    max_dp = max(0.0, cfg.supply_pressure_barg - min_p)
    max_v = max(pipe_velocities.values())

    return _FluidResult(
        fluid=fluid,
        lhv_mj_per_kg=lhv_mj_per_kg,
        total_mass_flow_kg_s=total_mass_flow,
        converged=True,
        failure_reason=None,
        min_pressure_barg=min_p,
        max_pressure_drop_bar=max_dp,
        max_velocity_m_s=max_v,
        junction_pressures=junction_pressures,
        pipe_velocities=pipe_velocities,
        junction_rows=junction_rows,
        pipe_rows=pipe_rows,
    )


def _raw_case(res: _FluidResult) -> dict[str, Any]:
    return {
        "fluid": res.fluid,
        "lhv_mj_per_kg": round(res.lhv_mj_per_kg, 6),
        "total_mass_flow_kg_s": round(res.total_mass_flow_kg_s, 6),
        "converged": res.converged,
        "failure_reason": res.failure_reason,
        "min_pressure_barg": (
            round(res.min_pressure_barg, 6) if res.min_pressure_barg is not None else None
        ),
        "max_pressure_drop_bar": (
            round(res.max_pressure_drop_bar, 6) if res.max_pressure_drop_bar is not None else None
        ),
        "max_velocity_m_s": (
            round(res.max_velocity_m_s, 6) if res.max_velocity_m_s is not None else None
        ),
        "junctions": res.junction_rows,
        "pipes": res.pipe_rows,
    }


def run(inputs: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    cfg = _parse_inputs(inputs)
    baseline = _solve_fluid(cfg, cfg.baseline_fluid)
    if not baseline.converged:
        raise ValueError(
            f"baseline fluid ({cfg.baseline_fluid}) failed to solve: {baseline.failure_reason}"
        )
    assert baseline.min_pressure_barg is not None
    assert baseline.max_pressure_drop_bar is not None
    assert baseline.max_velocity_m_s is not None

    target = _solve_fluid(cfg, cfg.target_fluid)

    baseline_breaks: list[str] = []
    if baseline.max_velocity_m_s > cfg.max_velocity_m_s:
        baseline_breaks.append("velocity")
    if baseline.min_pressure_barg < cfg.min_pressure_barg:
        baseline_breaks.append("pressure")
    baseline_within_limits = not baseline_breaks

    warnings: list[str] = []
    if baseline_breaks:
        warnings.append(
            f"Baseline fluid ({cfg.baseline_fluid}) already breaks limit(s): "
            f"{', '.join(baseline_breaks)}."
        )

    supply_demand = next(j.demand_mw_th for j in cfg.junctions if j.name == cfg.supply_junction)
    if supply_demand > 0:
        warnings.append(
            f"Local demand of {supply_demand:g} MW_th on supply_junction {cfg.supply_junction!r} "
            "is served directly at the supply point and does not traverse the pipeline network."
        )
    if cfg.supply_pressure_barg >= HIGH_PRESSURE_WARN_BARG:
        warnings.append(
            "supply_pressure_barg reaches or exceeds 80 bar_g; pandapipes uses a "
            "temperature-independent linear compressibility correlation Z(p), which can diverge "
            "at high pressure and elevated temperature (especially for methane/natural gas)."
        )

    velocity_ratio: float | None = None
    pressure_drop_ratio: float | None = None
    target_velocity_violations: int | None = None
    target_pressure_violations: int | None = None
    bottleneck_pipes: list[dict[str, Any]] = []
    low_pressure_junctions: list[dict[str, Any]] = []

    if target.converged:
        assert target.min_pressure_barg is not None
        assert target.max_pressure_drop_bar is not None
        assert target.max_velocity_m_s is not None

        if baseline.max_velocity_m_s > 0 and target.max_velocity_m_s > 0:
            ratio_v = round(target.max_velocity_m_s / baseline.max_velocity_m_s, 4)
            velocity_ratio = ratio_v if ratio_v > 0 else None
        if baseline.max_pressure_drop_bar > 0 and target.max_pressure_drop_bar > 0:
            ratio_dp = round(target.max_pressure_drop_bar / baseline.max_pressure_drop_bar, 4)
            pressure_drop_ratio = ratio_dp if ratio_dp > 0 else None

        violating_pipes = [
            (v, name) for name, v in target.pipe_velocities.items() if v > cfg.max_velocity_m_s
        ]
        violating_pipes.sort(key=lambda item: (-item[0], item[1]))
        target_velocity_violations = len(violating_pipes)
        bottleneck_pipes = [
            {
                "pipe": name,
                "max_velocity_m_s": round(v, 4),
                "baseline_velocity_m_s": round(baseline.pipe_velocities[name], 4),
            }
            for v, name in violating_pipes[:MAX_LISTED_VIOLATIONS]
        ]

        violating_junctions = [
            (p, name) for name, p in target.junction_pressures.items() if p < cfg.min_pressure_barg
        ]
        violating_junctions.sort(key=lambda item: (item[0], item[1]))
        target_pressure_violations = len(violating_junctions)
        low_pressure_junctions = [
            {
                "junction": name,
                "pressure_barg": round(p, 4),
                "baseline_pressure_barg": round(baseline.junction_pressures[name], 4),
            }
            for p, name in violating_junctions[:MAX_LISTED_VIOLATIONS]
        ]
        target_within_limits = target_velocity_violations == 0 and target_pressure_violations == 0
    else:
        target_within_limits = False
        reason = target.failure_reason or "did not converge"
        if reason.startswith("collapsed "):
            warnings.append(
                f"Target fluid ({cfg.target_fluid}) {reason}; conversion is "
                "hydraulically infeasible without network reinforcement."
            )
        else:
            warnings.append(
                f"Target fluid ({cfg.target_fluid}) {reason}; hydraulic feasibility could not "
                "be confirmed without network reinforcement or solver adjustment."
            )

    peak_observed_v = max(
        baseline.max_velocity_m_s,
        target.max_velocity_m_s if target.max_velocity_m_s is not None else 0.0,
    )
    if peak_observed_v > HIGH_VELOCITY_WARN_M_S:
        warnings.append(
            f"Peak pipe velocity ({peak_observed_v:.1f} m/s) exceeds {HIGH_VELOCITY_WARN_M_S:g} "
            "m/s; isothermal low-Mach pipe-flow assumptions lose accuracy at high velocities."
        )

    total_demand_mw_th = sum(j.demand_mw_th for j in cfg.junctions)
    normalized: dict[str, Any] = {
        "junctions": len(cfg.junctions),
        "pipes": len(cfg.pipes),
        "total_demand_mw_th": _round_positive(total_demand_mw_th, 6),
        "supply_pressure_barg": cfg.supply_pressure_barg,
        "min_pressure_barg": cfg.min_pressure_barg,
        "max_velocity_m_s": cfg.max_velocity_m_s,
        "baseline_fluid": cfg.baseline_fluid,
        "target_fluid": cfg.target_fluid,
        "baseline_within_limits": baseline_within_limits,
        "target_converged": target.converged,
        "target_within_limits": target_within_limits,
        "conversion_feasible": target_within_limits,
        "baseline_lhv_mj_per_kg": round(baseline.lhv_mj_per_kg, 4),
        "target_lhv_mj_per_kg": round(target.lhv_mj_per_kg, 4),
        "baseline_total_mass_flow_kg_s": _round_positive(baseline.total_mass_flow_kg_s, 6),
        "target_total_mass_flow_kg_s": _round_positive(target.total_mass_flow_kg_s, 6),
        "baseline_min_pressure_barg": round(baseline.min_pressure_barg, 6),
        "target_min_pressure_barg": (
            round(target.min_pressure_barg, 6) if target.min_pressure_barg is not None else None
        ),
        "baseline_max_pressure_drop_bar": round(baseline.max_pressure_drop_bar, 6),
        "target_max_pressure_drop_bar": (
            round(target.max_pressure_drop_bar, 6)
            if target.max_pressure_drop_bar is not None
            else None
        ),
        "baseline_max_velocity_m_s": round(baseline.max_velocity_m_s, 4),
        "target_max_velocity_m_s": (
            round(target.max_velocity_m_s, 4) if target.max_velocity_m_s is not None else None
        ),
        "velocity_ratio": velocity_ratio,
        "pressure_drop_ratio": pressure_drop_ratio,
        "target_velocity_violations": target_velocity_violations,
        "target_pressure_violations": target_pressure_violations,
        "bottleneck_pipes": bottleneck_pipes,
        "low_pressure_junctions": low_pressure_junctions,
    }

    settings = {key: value for key, value in inputs.items() if key not in ("junctions", "pipes")}
    raw = {
        "inputs": settings,
        "baseline": _raw_case(baseline),
        "target": _raw_case(target),
    }
    return normalized, raw, warnings
