"""Independent direct-CoolProp vapor-compression heat pump cycle solver for testing.

Computes enthalpy, entropy, saturation pressures, COP, Lorenz COP, shaft power, electrical input,
and mass flows directly from CoolProp.CoolProp.PropsSI without importing tespy.
Run inside the tespy adapter's venv as a subprocess from tests/adapters/test_tespy.py.
"""

import json
import sys
from typing import Any

import CoolProp.CoolProp as CP  # type: ignore[import-not-found]

_CP: Any = CP


def solve(inputs: dict[str, Any]) -> dict[str, float | None]:
    ref = str(inputs["refrigerant"])
    src_fluid = str(inputs.get("source_fluid", "Water"))
    q_cond_kw = float(inputs["heat_output_kw"])
    src_in_c = float(inputs["source_in_c"])
    src_out_c = float(inputs["source_out_c"])
    snk_in_c = float(inputs["sink_in_c"])
    snk_out_c = float(inputs["sink_out_c"])
    eta_s = float(inputs.get("compressor_isentropic_efficiency", 0.78))
    eta_m = float(inputs.get("motor_efficiency", 0.95))
    evap_pinch = float(inputs.get("evaporator_pinch_k", 5.0))
    cond_pinch = float(inputs.get("condenser_pinch_k", 5.0))
    sh_k = float(inputs.get("superheat_k", 5.0))
    sc_k = float(inputs.get("subcooling_k", 2.0))

    t_evap_k = (src_out_c - evap_pinch) + 273.15
    t_cond_k = (snk_out_c + cond_pinch) + 273.15
    p_evap_pa = float(_CP.PropsSI("P", "T", t_evap_k, "Q", 1.0, ref))
    p_cond_pa = float(_CP.PropsSI("P", "T", t_cond_k, "Q", 0.0, ref))

    if sh_k > 0:
        h1 = float(_CP.PropsSI("H", "P", p_evap_pa, "T", t_evap_k + sh_k, ref))
        s1 = float(_CP.PropsSI("S", "P", p_evap_pa, "T", t_evap_k + sh_k, ref))
    else:
        h1 = float(_CP.PropsSI("H", "P", p_evap_pa, "Q", 1.0, ref))
        s1 = float(_CP.PropsSI("S", "P", p_evap_pa, "Q", 1.0, ref))

    h2s = float(_CP.PropsSI("H", "P", p_cond_pa, "S", s1, ref))
    h2 = h1 + (h2s - h1) / eta_s
    t2_c = float(_CP.PropsSI("T", "P", p_cond_pa, "H", h2, ref)) - 273.15

    if sc_k > 0:
        h3 = float(_CP.PropsSI("H", "P", p_cond_pa, "T", t_cond_k - sc_k, ref))
    else:
        h3 = float(_CP.PropsSI("H", "P", p_cond_pa, "Q", 0.0, ref))
    h4 = h3

    m_ref = (q_cond_kw * 1000.0) / (h2 - h3)
    p_shaft_kw = m_ref * (h2 - h1) / 1000.0
    p_elec_kw = p_shaft_kw / eta_m
    q_evap_kw = m_ref * (h1 - h4) / 1000.0
    cycle_cop = q_cond_kw / p_shaft_kw
    cop = q_cond_kw / p_elec_kw

    p_src_pa = 10e5 if src_fluid == "Water" else 1.01325e5
    h_src_in = float(_CP.PropsSI("H", "P", p_src_pa, "T", src_in_c + 273.15, src_fluid))
    s_src_in = float(_CP.PropsSI("S", "P", p_src_pa, "T", src_in_c + 273.15, src_fluid))
    h_src_out = float(_CP.PropsSI("H", "P", p_src_pa, "T", src_out_c + 273.15, src_fluid))
    s_src_out = float(_CP.PropsSI("S", "P", p_src_pa, "T", src_out_c + 273.15, src_fluid))
    m_src = (q_evap_kw * 1000.0) / (h_src_in - h_src_out)

    h_snk_in = float(_CP.PropsSI("H", "P", 10e5, "T", snk_in_c + 273.15, "Water"))
    s_snk_in = float(_CP.PropsSI("S", "P", 10e5, "T", snk_in_c + 273.15, "Water"))
    h_snk_out = float(_CP.PropsSI("H", "P", 10e5, "T", snk_out_c + 273.15, "Water"))
    s_snk_out = float(_CP.PropsSI("S", "P", 10e5, "T", snk_out_c + 273.15, "Water"))
    m_snk = (q_cond_kw * 1000.0) / (h_snk_out - h_snk_in)

    t_mean_src = (h_src_in - h_src_out) / (s_src_in - s_src_out)
    t_mean_snk = (h_snk_out - h_snk_in) / (s_snk_out - s_snk_in)
    lorenz_cop = None if t_mean_snk <= t_mean_src else t_mean_snk / (t_mean_snk - t_mean_src)
    second_law = None if lorenz_cop is None else cop / lorenz_cop

    evap_min_pinch = min(evap_pinch, src_in_c - (src_out_c - evap_pinch + sh_k))
    cond_min_pinch = min(cond_pinch, (snk_out_c + cond_pinch - sc_k) - snk_in_c)

    return {
        "heat_output_kw": q_cond_kw,
        "evaporator_heat_kw": q_evap_kw,
        "compressor_shaft_power_kw": p_shaft_kw,
        "electrical_input_kw": p_elec_kw,
        "cop": cop,
        "cycle_cop": cycle_cop,
        "lorenz_cop": lorenz_cop,
        "second_law_efficiency": second_law,
        "evaporating_temp_c": src_out_c - evap_pinch,
        "condensing_temp_c": snk_out_c + cond_pinch,
        "evaporator_pressure_bar": p_evap_pa / 1e5,
        "condenser_pressure_bar": p_cond_pa / 1e5,
        "pressure_ratio": p_cond_pa / p_evap_pa,
        "compressor_discharge_c": t2_c,
        "refrigerant_mass_flow_kg_s": m_ref,
        "source_mass_flow_kg_s": m_src,
        "sink_mass_flow_kg_s": m_snk,
        "evaporator_min_pinch_k": evap_min_pinch,
        "condenser_min_pinch_k": cond_min_pinch,
    }


def main() -> None:
    data = json.loads(sys.stdin.read())
    print(json.dumps(solve(data)))


if __name__ == "__main__":
    main()
