"""Steady-state subcritical vapor-compression heat pump model using TESPy."""

from __future__ import annotations

import math
from dataclasses import dataclass
from importlib.metadata import version as package_version
from typing import Any

import tespy.components as _components  # pyright: ignore[reportMissingImports]
import tespy.connections as _connections  # pyright: ignore[reportMissingImports]
import tespy.networks as _networks  # pyright: ignore[reportMissingImports]
import tespy.tools.fluid_properties as _fluid_props  # pyright: ignore[reportMissingImports]

# Third-party engines lack type stubs; Any keeps strict mode at this boundary.
COMPONENTS: Any = _components  # pyright: ignore[reportUnknownVariableType]
CONNECTIONS: Any = _connections  # pyright: ignore[reportUnknownVariableType]
NETWORKS: Any = _networks  # pyright: ignore[reportUnknownVariableType]
FLUID_PROPS: Any = _fluid_props  # pyright: ignore[reportUnknownVariableType]

VERSION = package_version("tespy")

# (triple_point_c, critical_temp_c, eos_max_temp_c) from CoolProp 8.1.0 equations of state.
REFRIGERANT_LIMITS_C: dict[str, tuple[float, float, float]] = {
    "R290": (-187.62, 96.74, 376.85),
    "R717": (-77.65, 132.41, 451.85),
    "R600a": (-159.42, 134.66, 301.85),
    "R600": (-138.25, 151.98, 301.85),
    "R1234ze(E)": (-104.53, 109.36, 146.85),
    "R1233zd(E)": (-107.40, 165.71, 176.85),
    "R134a": (-103.30, 101.06, 181.85),
}
SOURCE_FLUIDS = ("Water", "Air")
WATER_LOOP_PRESSURE_BAR = 10.0
AIR_LOOP_PRESSURE_BAR = 1.01325
MIN_SUBCRITICAL_MARGIN_K = 3.0
MIN_TRIPLE_MARGIN_K = 5.0
WATER_MIN_C = 0.5
WATER_MAX_C = 165.0
MIN_ISENTROPIC_EFFICIENCY = 0.3
HIGH_DISCHARGE_WARN_C = 150.0
HIGH_PRESSURE_RATIO_WARN = 8.0
WATER_FREEZE_WARN_C = 4.0
COMPRESSION_PATH_STEPS = 20

ASSUMPTIONS = [
    "Single-stage subcritical vapor-compression heat pump solved at one steady-state design point.",
    "Zero pressure drop across the evaporator and condenser (pr1 = pr2 = 1.0); "
    "adiabatic components.",
    "Sink water (and water heat source, when selected) is modelled as pressurized liquid at "
    "10 bar; air heat source is dry air at 1.01325 bar.",
    "Electrical input equals TESPy compressor shaft power divided by motor_efficiency; "
    "source/sink pumps, fans, and defrost loads are excluded.",
    "Lorenz COP uses exact thermodynamic mean sink and source temperatures (delta_h / delta_s); "
    "second_law_efficiency is cop / lorenz_cop (null when source and sink glides overlap).",
]


@dataclass(frozen=True)
class _DesignInputs:
    heat_output_kw: float
    source_in_c: float
    source_out_c: float
    sink_in_c: float
    sink_out_c: float
    refrigerant: str
    source_fluid: str
    eta_s: float
    eta_m: float
    evap_pinch_k: float
    cond_pinch_k: float
    superheat_k: float
    subcooling_k: float


def _finite_float(raw: dict[str, Any], key: str, default: float | None = None) -> float:
    val = raw.get(key, default)
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{key} must be a finite number")
    num = float(val)
    if not math.isfinite(num):
        raise ValueError(f"{key} must be a finite number")
    return num


def _opt_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _parse_and_validate(inputs: dict[str, Any]) -> _DesignInputs:
    refrigerant = str(inputs.get("refrigerant", ""))
    if refrigerant not in REFRIGERANT_LIMITS_C:
        allowed = ", ".join(REFRIGERANT_LIMITS_C)
        raise ValueError(f"Unsupported refrigerant {refrigerant!r}; allowed: {allowed}.")
    source_fluid = str(inputs.get("source_fluid", "Water"))
    if source_fluid not in SOURCE_FLUIDS:
        raise ValueError(f"Unsupported source_fluid {source_fluid!r}; allowed: Water, Air.")

    cfg = _DesignInputs(
        heat_output_kw=_finite_float(inputs, "heat_output_kw"),
        source_in_c=_finite_float(inputs, "source_in_c"),
        source_out_c=_finite_float(inputs, "source_out_c"),
        sink_in_c=_finite_float(inputs, "sink_in_c"),
        sink_out_c=_finite_float(inputs, "sink_out_c"),
        refrigerant=refrigerant,
        source_fluid=source_fluid,
        eta_s=_finite_float(inputs, "compressor_isentropic_efficiency", 0.78),
        eta_m=_finite_float(inputs, "motor_efficiency", 0.95),
        evap_pinch_k=_finite_float(inputs, "evaporator_pinch_k", 5.0),
        cond_pinch_k=_finite_float(inputs, "condenser_pinch_k", 5.0),
        superheat_k=_finite_float(inputs, "superheat_k", 5.0),
        subcooling_k=_finite_float(inputs, "subcooling_k", 2.0),
    )

    if cfg.heat_output_kw <= 0.0:
        raise ValueError("heat_output_kw must be strictly positive.")
    if not (MIN_ISENTROPIC_EFFICIENCY <= cfg.eta_s <= 1.0):
        raise ValueError(
            f"compressor_isentropic_efficiency must be in [{MIN_ISENTROPIC_EFFICIENCY}, 1]."
        )
    if not (0.5 <= cfg.eta_m <= 1.0):
        raise ValueError("motor_efficiency must be in [0.5, 1].")
    if cfg.evap_pinch_k <= 0.0 or cfg.cond_pinch_k <= 0.0:
        raise ValueError("evaporator_pinch_k and condenser_pinch_k must be strictly positive.")
    if cfg.superheat_k < 0.0 or cfg.subcooling_k < 0.0:
        raise ValueError("superheat_k and subcooling_k must be non-negative.")

    if cfg.source_out_c >= cfg.source_in_c:
        raise ValueError(
            f"source_out_c ({cfg.source_out_c} C) must be strictly below "
            f"source_in_c ({cfg.source_in_c} C) so the source delivers heat."
        )
    if cfg.sink_out_c <= cfg.sink_in_c:
        raise ValueError(
            f"sink_out_c ({cfg.sink_out_c} C) must be strictly above "
            f"sink_in_c ({cfg.sink_in_c} C) so the sink absorbs heat."
        )
    if cfg.sink_out_c <= cfg.source_in_c:
        raise ValueError(
            f"sink_out_c ({cfg.sink_out_c} C) must exceed source_in_c ({cfg.source_in_c} C); "
            "direct heat exchange applies without a heat pump."
        )

    if cfg.source_fluid == "Water":
        if cfg.source_out_c <= WATER_MIN_C:
            raise ValueError(
                f"Water source_out_c ({cfg.source_out_c} C) is at or below freezing safety "
                f"limit ({WATER_MIN_C} C); raise source_out_c or select Air source."
            )
        if cfg.source_in_c > WATER_MAX_C:
            raise ValueError(
                f"Water source_in_c ({cfg.source_in_c} C) exceeds pressurized liquid limit "
                f"({WATER_MAX_C} C at {WATER_LOOP_PRESSURE_BAR:g} bar)."
            )
    if cfg.sink_in_c <= WATER_MIN_C:
        raise ValueError(f"Sink water sink_in_c ({cfg.sink_in_c} C) must exceed {WATER_MIN_C} C.")
    if cfg.sink_out_c > WATER_MAX_C:
        raise ValueError(
            f"Sink water sink_out_c ({cfg.sink_out_c} C) exceeds pressurized liquid limit "
            f"({WATER_MAX_C} C at {WATER_LOOP_PRESSURE_BAR:g} bar)."
        )

    t_evap_c = cfg.source_out_c - cfg.evap_pinch_k
    t_cond_c = cfg.sink_out_c + cfg.cond_pinch_k
    if t_cond_c <= t_evap_c:
        raise ValueError(
            f"Condensing temperature ({t_cond_c:.2f} C) must exceed evaporating temperature "
            f"({t_evap_c:.2f} C)."
        )
    if t_evap_c + cfg.superheat_k >= cfg.source_in_c:
        raise ValueError(
            f"Evaporator superheat_k ({cfg.superheat_k} K) raises refrigerant outlet "
            f"({t_evap_c + cfg.superheat_k:.2f} C) to or above source_in_c ({cfg.source_in_c} C), "
            "creating a temperature cross. Reduce superheat_k or evaporator_pinch_k."
        )
    if t_cond_c - cfg.subcooling_k <= cfg.sink_in_c:
        raise ValueError(
            f"Condenser subcooling_k ({cfg.subcooling_k} K) lowers refrigerant outlet "
            f"({t_cond_c - cfg.subcooling_k:.2f} C) to or below sink_in_c ({cfg.sink_in_c} C), "
            "creating a temperature cross. Reduce subcooling_k or increase condenser_pinch_k."
        )
    if t_cond_c - cfg.subcooling_k <= t_evap_c:
        raise ValueError(
            f"Condenser subcooling_k ({cfg.subcooling_k} K) cools liquid below evaporating "
            f"temperature ({t_evap_c:.2f} C); reduce subcooling_k."
        )

    t_triple, t_crit, _ = REFRIGERANT_LIMITS_C[cfg.refrigerant]
    max_subcrit = t_crit - MIN_SUBCRITICAL_MARGIN_K
    if t_cond_c > max_subcrit:
        raise ValueError(
            f"Condensing temperature ({t_cond_c:.2f} C) exceeds the subcritical limit "
            f"({max_subcrit:.2f} C, {MIN_SUBCRITICAL_MARGIN_K:g} K below {cfg.refrigerant}'s "
            f"critical temperature {t_crit:.2f} C). Choose a higher-critical-temperature "
            "refrigerant (such as R1234ze(E), R717, R600a, R600, or R1233zd(E))."
        )
    min_evap = t_triple + MIN_TRIPLE_MARGIN_K
    if t_evap_c <= min_evap:
        raise ValueError(
            f"Evaporating temperature ({t_evap_c:.2f} C) is at or below the safe margin above "
            f"{cfg.refrigerant}'s triple point ({t_triple:.2f} C)."
        )
    return cfg


def _state_point(name: str, fluid: str, conn: Any) -> dict[str, Any]:
    x_val = _opt_float(conn.x.val)
    phase_val = str(getattr(conn.phase, "val", ""))
    return {
        "name": name,
        "fluid": fluid,
        "mass_flow_kg_s": float(conn.m.val),
        "pressure_bar": float(conn.p.val),
        "temperature_c": float(conn.T.val),
        "enthalpy_kj_kg": float(conn.h.val),
        "vapor_quality": x_val,
        "phase": phase_val,
    }


def _check_compression_path(cfg: _DesignInputs, c1: Any, c2: Any) -> None:
    """Refuse wet compression at discharge or any intermediate pressure inside the compressor."""
    phase2 = str(getattr(c2.phase, "val", ""))
    x2 = _opt_float(c2.x.val)
    if phase2 != "g" or (x2 is not None and x2 < 1.0 - 1e-6):
        qual = f" (vapor quality {x2:.3f})" if x2 is not None else ""
        raise ValueError(
            f"Compressor discharge enters the two-phase wet-vapor region{qual} for "
            f"{cfg.refrigerant} at these temperatures; real compressors cannot run wet. "
            "Increase superheat_k or choose another refrigerant."
        )

    p1_pa = float(c1.p.val_SI)
    h1_j = float(c1.h.val_SI)
    p2_pa = float(c2.p.val_SI)
    fluid_data = c1.fluid_data
    mixing_rule = c1.mixing_rule

    min_q = 1.0
    wet_p_bar: float | None = None
    for step in range(1, COMPRESSION_PATH_STEPS):
        pk = p1_pa + (p2_pa - p1_pa) * step / COMPRESSION_PATH_STEPS
        hk_s = float(FLUID_PROPS.isentropic(p1_pa, h1_j, pk, fluid_data, mixing_rule))
        hk = h1_j + (hk_s - h1_j) / cfg.eta_s
        phase_k = str(FLUID_PROPS.phase_mix_ph(pk, hk, fluid_data, mixing_rule))
        qk = _opt_float(FLUID_PROPS.Q_mix_ph(pk, hk, fluid_data, mixing_rule))
        if phase_k != "g" or (qk is not None and qk < 1.0 - 1e-6):
            q_here = qk if qk is not None else 0.0
            if q_here < min_q or wet_p_bar is None:
                min_q = q_here
                wet_p_bar = pk / 1e5

    if wet_p_bar is not None:
        raise ValueError(
            f"Mid-compressor wet compression detected for {cfg.refrigerant} "
            f"(minimum vapor quality {min_q:.3f} near {wet_p_bar:.2f} bar before re-evaporating "
            "at discharge); real compressors cannot run wet. Increase superheat_k or choose "
            "another refrigerant."
        )


def _lorenz_cop(c11: Any, c12: Any, c21: Any, c22: Any) -> float | None:
    """Exact Second-Law Lorenz COP from thermodynamic entropic-mean temperatures (delta_h/delta_s).

    Returns None when source and sink temperature glides overlap (T_mean_sink <= T_mean_source).
    """
    dh_src = float(c11.h.val_SI) - float(c12.h.val_SI)
    ds_src = float(c11.s.val_SI) - float(c12.s.val_SI)
    dh_snk = float(c22.h.val_SI) - float(c21.h.val_SI)
    ds_snk = float(c22.s.val_SI) - float(c21.s.val_SI)
    if not (ds_src > 0.0 and ds_snk > 0.0):
        raise ValueError("Source and sink entropy changes must be positive.")
    t_mean_src = dh_src / ds_src
    t_mean_snk = dh_snk / ds_snk
    if t_mean_snk <= t_mean_src:
        return None
    return t_mean_snk / (t_mean_snk - t_mean_src)


def _collect_warnings(
    cfg: _DesignInputs,
    *,
    cop: float,
    lorenz_cop: float | None,
    t_evap_c: float,
    p_evap_bar: float,
    pressure_ratio: float,
    t_discharge_c: float,
    evap_min_pinch_k: float,
    cond_min_pinch_k: float,
) -> list[str]:
    warnings: list[str] = []
    if cop <= 1.0:
        warnings.append(
            f"Motor-terminal COP ({cop:.3f}) is at or below 1.0; direct electric resistance "
            "heating uses equal or less electricity at these conditions."
        )
    if lorenz_cop is None:
        warnings.append(
            "Source and sink temperature glides overlap (mean sink temperature <= mean source "
            "temperature); direct heat recovery could supply part of the load before the heat pump."
        )
    if t_discharge_c > HIGH_DISCHARGE_WARN_C:
        warnings.append(
            f"Compressor discharge temperature ({t_discharge_c:.1f} C) exceeds "
            f"{HIGH_DISCHARGE_WARN_C:g} C; single-stage compressors typically require two-stage "
            "compression, desuperheating, or another refrigerant."
        )
    if pressure_ratio > HIGH_PRESSURE_RATIO_WARN:
        warnings.append(
            f"Compressor pressure ratio ({pressure_ratio:.2f}) exceeds "
            f"{HIGH_PRESSURE_RATIO_WARN:g}; a two-stage or cascade cycle is usually needed at "
            "this temperature lift."
        )
    if p_evap_bar < AIR_LOOP_PRESSURE_BAR:
        warnings.append(
            f"Evaporator pressure ({p_evap_bar:.3f} bar) is sub-atmospheric; real systems "
            "require vacuum-tight construction and non-condensable purge."
        )
    if cfg.source_fluid == "Water" and (cfg.source_out_c < WATER_FREEZE_WARN_C or t_evap_c <= 0.0):
        warnings.append(
            f"Water source_out_c ({cfg.source_out_c:.1f} C) or evaporating temperature "
            f"({t_evap_c:.1f} C) poses an evaporator freezing risk; a glycol brine loop is "
            "typically required."
        )
    if cfg.source_fluid == "Air" and t_evap_c < 0.0:
        warnings.append(
            f"Evaporating temperature ({t_evap_c:.1f} C) is below 0 C on an air source; "
            "frost buildup and defrost energy penalties are not modelled."
        )
    if evap_min_pinch_k < cfg.evap_pinch_k - 1e-3:
        warnings.append(
            f"Evaporator hot-end approach ({evap_min_pinch_k:.2f} K) is tighter than "
            f"evaporator_pinch_k ({cfg.evap_pinch_k:g} K) due to superheat_k."
        )
    if cond_min_pinch_k < cfg.cond_pinch_k - 1e-3:
        warnings.append(
            f"Condenser cold-end approach ({cond_min_pinch_k:.2f} K) is tighter than "
            f"condenser_pinch_k ({cfg.cond_pinch_k:g} K) due to subcooling_k."
        )
    return warnings


def run(inputs: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    cfg = _parse_and_validate(inputs)
    target_evap_c = cfg.source_out_c - cfg.evap_pinch_k

    nw: Any = NETWORKS.Network(iterinfo=False)
    nw.units.set_defaults(
        temperature="degC",
        pressure="bar",
        enthalpy="kJ / kg",
        power="kW",
        heat="kW",
    )

    cc: Any = COMPONENTS.CycleCloser("cycle closer")
    comp: Any = COMPONENTS.Compressor("compressor")
    cond: Any = COMPONENTS.Condenser("condenser")
    valve: Any = COMPONENTS.Valve("valve")
    evap: Any = COMPONENTS.HeatExchanger("evaporator")

    src_in: Any = COMPONENTS.Source("source in")
    src_out: Any = COMPONENTS.Sink("source out")
    snk_in: Any = COMPONENTS.Source("sink in")
    snk_out: Any = COMPONENTS.Sink("sink out")

    c0: Any = CONNECTIONS.Connection(evap, "out2", cc, "in1", label="0")
    c1: Any = CONNECTIONS.Connection(cc, "out1", comp, "in1", label="1")
    c2: Any = CONNECTIONS.Connection(comp, "out1", cond, "in1", label="2")
    c3: Any = CONNECTIONS.Connection(cond, "out1", valve, "in1", label="3")
    c4: Any = CONNECTIONS.Connection(valve, "out1", evap, "in2", label="4")
    c11: Any = CONNECTIONS.Connection(src_in, "out1", evap, "in1", label="11")
    c12: Any = CONNECTIONS.Connection(evap, "out1", src_out, "in1", label="12")
    c21: Any = CONNECTIONS.Connection(snk_in, "out1", cond, "in2", label="21")
    c22: Any = CONNECTIONS.Connection(cond, "out2", snk_out, "in1", label="22")
    nw.add_conns(c0, c1, c2, c3, c4, c11, c12, c21, c22)

    comp.set_attr(eta_s=cfg.eta_s)
    if cfg.subcooling_k > 0.0:
        cond.set_attr(
            pr1=1.0, pr2=1.0, Q=-cfg.heat_output_kw, ttd_u=cfg.cond_pinch_k, subcooling=True
        )
        c3.set_attr(td_bubble=cfg.subcooling_k)
    else:
        cond.set_attr(
            pr1=1.0, pr2=1.0, Q=-cfg.heat_output_kw, ttd_u=cfg.cond_pinch_k, subcooling=False
        )

    # Pin evaporator saturation temperature via T_dew on c1 rather than evap.ttd_l so non-two-phase
    # expansion exits (100% vapor flash or subcooled liquid) stay at p_sat(T_evap) and get a clear
    # physical refusal instead of solver drift.
    evap.set_attr(pr1=1.0, pr2=1.0)
    if cfg.superheat_k > 0.0:
        c1.set_attr(fluid={cfg.refrigerant: 1}, T_dew=target_evap_c, td_dew=cfg.superheat_k)
    else:
        c1.set_attr(fluid={cfg.refrigerant: 1}, T_dew=target_evap_c, x=1.0)

    p_src = WATER_LOOP_PRESSURE_BAR if cfg.source_fluid == "Water" else AIR_LOOP_PRESSURE_BAR
    c11.set_attr(fluid={cfg.source_fluid: 1}, p=p_src, T=cfg.source_in_c)
    c12.set_attr(T=cfg.source_out_c)
    c21.set_attr(fluid={"Water": 1}, p=WATER_LOOP_PRESSURE_BAR, T=cfg.sink_in_c)
    c22.set_attr(T=cfg.sink_out_c)

    try:
        nw.solve("design")
    except Exception as exc:
        raise ValueError(
            f"TESPy failed to solve the {cfg.refrigerant} heat pump cycle: {exc}"
        ) from exc

    status = getattr(nw, "status", 0)
    if status not in (0, 1) or bool(getattr(nw, "lin_dep", False)):
        raise ValueError(f"TESPy did not converge for {cfg.refrigerant} (status={status}).")

    # Run physical state checks before rejecting status=1 (TESPy component-bound flag) so physical
    # refusals such as 100%-flashed valve exit or wet compression report the true physical cause.
    phase4 = str(getattr(c4.phase, "val", ""))
    x4 = _opt_float(c4.x.val)
    if phase4 != "tp" or x4 is None or not (0.0 < x4 < 1.0):
        raise ValueError(
            f"Expansion valve exit is not two-phase (phase={phase4!r}, x={x4}) for "
            f"{cfg.refrigerant}; check subcooling_k, superheat_k, and temperature lift."
        )

    _check_compression_path(cfg, c1, c2)

    t_dis_c = float(c2.T.val)
    _, _, t_max_c = REFRIGERANT_LIMITS_C[cfg.refrigerant]
    if not math.isfinite(t_dis_c) or t_dis_c > t_max_c:
        raise ValueError(
            f"Compressor discharge temperature ({t_dis_c:.2f} C) exceeds {cfg.refrigerant}'s "
            f"CoolProp equation-of-state upper limit ({t_max_c:.2f} C). Raise "
            "compressor_isentropic_efficiency, lower temperature lift, or choose another fluid."
        )

    evap_min_pinch = float(evap.ttd_min.val)
    cond_min_pinch = float(cond.ttd_min.val)
    if not (math.isfinite(evap_min_pinch) and evap_min_pinch > 0.0):
        raise ValueError(f"Evaporator pinch violation after solve (ttd_min={evap_min_pinch}).")
    if not (math.isfinite(cond_min_pinch) and cond_min_pinch > 0.0):
        raise ValueError(f"Condenser pinch violation after solve (ttd_min={cond_min_pinch}).")

    q_cond = -float(cond.Q.val)
    q_evap = -float(evap.Q.val)
    p_shaft = float(comp.P.val)
    p_evap = float(c1.p.val)
    p_cond = float(c2.p.val)
    t_evap_c = float(c1.T_dew.val)
    t_cond_c = float(c3.T_bubble.val)
    m_ref = float(c1.m.val)
    m_src = float(c11.m.val)
    m_snk = float(c21.m.val)

    checks = (q_cond, q_evap, p_shaft, p_evap, p_cond, m_ref, m_src, m_snk)
    if not all(math.isfinite(v) and v > 0.0 for v in checks) or p_cond <= p_evap:
        raise ValueError("TESPy returned a non-physical state (non-positive flow, power, or lift).")
    if status != 0:
        raise ValueError(f"TESPy did not converge cleanly for {cfg.refrigerant} (status={status}).")
    if abs(q_cond - (q_evap + p_shaft)) / q_cond > 1e-4:
        raise ValueError(
            f"First-law energy balance residual too large: Q_cond={q_cond:.3f}, "
            f"Q_evap+P_shaft={q_evap + p_shaft:.3f}."
        )

    p_elec = p_shaft / cfg.eta_m
    cycle_cop = q_cond / p_shaft
    cop = q_cond / p_elec
    lorenz = _lorenz_cop(c11, c12, c21, c22)
    second_law = None if lorenz is None else cop / lorenz
    pressure_ratio = p_cond / p_evap

    normalized: dict[str, Any] = {
        "refrigerant": cfg.refrigerant,
        "source_fluid": cfg.source_fluid,
        "heat_output_kw": round(q_cond, 4),
        "evaporator_heat_kw": round(q_evap, 4),
        "compressor_shaft_power_kw": round(p_shaft, 4),
        "electrical_input_kw": round(p_elec, 4),
        "cop": round(cop, 5),
        "cycle_cop": round(cycle_cop, 5),
        "lorenz_cop": None if lorenz is None else round(lorenz, 5),
        "second_law_efficiency": None if second_law is None else round(second_law, 5),
        "evaporating_temp_c": round(t_evap_c, 4),
        "condensing_temp_c": round(t_cond_c, 4),
        "evaporator_pressure_bar": round(p_evap, 5),
        "condenser_pressure_bar": round(p_cond, 5),
        "pressure_ratio": round(pressure_ratio, 5),
        "compressor_discharge_c": round(t_dis_c, 4),
        "refrigerant_mass_flow_kg_s": round(m_ref, 5),
        "source_mass_flow_kg_s": round(m_src, 5),
        "sink_mass_flow_kg_s": round(m_snk, 5),
        "evaporator_min_pinch_k": round(evap_min_pinch, 4),
        "condenser_min_pinch_k": round(cond_min_pinch, 4),
    }

    raw: dict[str, Any] = {
        "summary": normalized,
        "compressor": {
            "shaft_power_kw": p_shaft,
            "electrical_input_kw": p_elec,
            "isentropic_efficiency": cfg.eta_s,
            "motor_efficiency": cfg.eta_m,
            "pressure_ratio": pressure_ratio,
            "discharge_temp_c": t_dis_c,
        },
        "heat_exchangers": {
            "evaporator": {
                "duty_kw": q_evap,
                "ttd_u_k": float(evap.ttd_u.val),
                "ttd_l_k": float(evap.ttd_l.val),
                "min_pinch_k": evap_min_pinch,
            },
            "condenser": {
                "duty_kw": q_cond,
                "ttd_u_k": float(cond.ttd_u.val),
                "ttd_l_k": float(cond.ttd_l.val),
                "min_pinch_k": cond_min_pinch,
            },
        },
        "state_points": [
            _state_point("evap_out", cfg.refrigerant, c1),
            _state_point("comp_out", cfg.refrigerant, c2),
            _state_point("cond_out", cfg.refrigerant, c3),
            _state_point("valve_out", cfg.refrigerant, c4),
            _state_point("source_in", cfg.source_fluid, c11),
            _state_point("source_out", cfg.source_fluid, c12),
            _state_point("sink_in", "Water", c21),
            _state_point("sink_out", "Water", c22),
        ],
    }

    warnings = _collect_warnings(
        cfg,
        cop=cop,
        lorenz_cop=lorenz,
        t_evap_c=t_evap_c,
        p_evap_bar=p_evap,
        pressure_ratio=pressure_ratio,
        t_discharge_c=t_dis_c,
        evap_min_pinch_k=evap_min_pinch,
        cond_min_pinch_k=cond_min_pinch,
    )
    return normalized, raw, warnings
