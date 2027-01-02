# tespy heat pump sizing golden case

| File | Source | Licence |
|---|---|---|
| `heat_pump_design.input.json` | written by gta, synthetic 2 MW waste-water-to-district-heat R290 case | CC0-1.0 |
| `heat_pump_design.result.json` | `tespy` 0.12.2 (CoolProp 8.1.0) on that input (`source_fluid: Water`, `compressor_isentropic_efficiency: 0.78`, `motor_efficiency: 0.95`, `evaporator_pinch_k: 5`, `condenser_pinch_k: 5`, `superheat_k: 5`, `subcooling_k: 2`) | CC0-1.0 |

`tests/adapters/test_tespy.py` checks `tespy` against an independent direct-`CoolProp` enthalpy/entropy state-point solver across all seven supported refrigerants (`R290`, `R717`, `R600a`, `R600`, `R1234ze(E)`, `R1233zd(E)`, `R134a`) and both `Water` and `Air` sources.

Regenerate the result only after an engine or equation-of-state bump, in its own PR, and say why the numbers moved.
