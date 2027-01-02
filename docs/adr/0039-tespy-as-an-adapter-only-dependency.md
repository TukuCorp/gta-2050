# 0039. TESPy as an adapter-only dependency

Date: 2027-01-02

## Status

Accepted

## Context

M9 wraps tools from `catalog/catalog.csv` (#9). After `oemof-solph` (ADR 0038), every remaining scored tool in `catalog/scores.yaml` is either blocked by runtime/size/upkeep limits or held for later:

| Tool | Score | Why not now |
|---|---|---|
| Calliope | 10 | `calliope==0.7.0` requires Python 3.12; gta supports 3.11 |
| PyPSA | 10 | ~801 MB and 60+ dependencies (ADR 0036); every user pays in `gta doctor` |
| HOPP | 10 | 46 dependencies, some without binary wheels (ADR 0036); 2 authors in 12 months |
| SBTi Temperature Alignment tool | 10 | Implements v1.0 of its method; last PyPI release in 2020; 2 authors |
| EnergyPlus | 9 | Full building simulator requiring an IDF model (ADR 0037) |
| Temoa | 9 | Requires Python 3.12 (ADR 0037) |
| pymrio, bonsai_ipcc, eCalc, useeior, CityCatalyst, Kausal Paths | 6–9 | Greenhouse-gas and input-output accounting; held for a later milestone |
| PUDL | 8 | US utility data integration library rather than a simulation engine |
| PowerModels.jl, GenX | 7–8 | Julia engines; not on a runtime the hub already supports |
| brightway2 | 8 | LCA framework needing external LCI databases; 1 author in 12 months |
| OSeMOSYS, MESSAGEix | 6–7 | Multi-language / external-solver frameworks |

Scanning the unscored active permissive Python engines already listed in `catalog/catalog.csv` identifies `tespy` (Thermal Engineering Systems in Python, MIT, 24 authors in 12 months, `Consumption / Buildings and Heating`), maintained under the same `oemof` organisation as `oemof-solph`. Scoring it on the DEC-016 rubric (`catalog/README.md`) gives 10 of 12 (`alive: 2`, `licence: 2`, `interface: 2`, `synthetic_data: 2`, `flagship_fit: 0`, `runtime_cost: 2`) — a wrap candidate.

No existing gta adapter covers heat electrification. Industrial and district heat pumps are a core transition lever, and practitioners routinely need real-refrigerant COP, electrical power demand, operating pressures, and compressor limits for a given heat source and delivery temperature. `tespy==0.12.2` installs from binary wheels on Python 3.11 (Windows and Linux, ~271 MB, smaller than `pandapower-n1`'s ~350 MB) with no external solver binary and no network calls.

## Decision

- Score `tespy` in `catalog/scores.yaml` (10 of 12) and pin `tespy==0.12.2` in `adapters/tespy/requirements.in` and its hash-pinned `requirements.lock`, compiled with `uv pip compile requirements.in --universal --generate-hashes --python-version 3.11 --exclude-newer 2026-12-19 -o requirements.lock` as ADR 0011 describes. The hub, dev, and test environments do not install it.
- The adapter imports only `tespy` (plus the Python standard library); it never imports `CoolProp` directly, letting TESPy solve the entire thermodynamic network (saturation pressures, enthalpies, mass flows, and heat-exchanger terminal temperature differences).
- The one run type, `heat_pump_design`, models a steady-state single-stage subcritical vapor-compression heat pump (`CycleCloser`, `Compressor`, `Condenser`, `Valve`, `HeatExchanger`) lifting heat from a `Water` (10 bar liquid loop) or `Air` (1.01325 bar) source to a pressurized `Water` (10 bar) sink.
- Refrigerants are restricted to an explicit allowlist of seven standard subcritical working fluids (`R290`, `R717`, `R600a`, `R600`, `R1234ze(E)`, `R1233zd(E)`, `R134a`) so arbitrary CoolProp backend strings cannot be injected and each fluid's exact critical and triple temperatures are checked before solving. Transcritical cycles (such as `R744`/CO2) are out of scope and noted in `limitations`.
- Honest refusals catch unphysical inputs and cycles before or after solving: inverted source or sink temperatures, sink supply at or below source inlet (where direct heat exchange applies), freezing source water (`<= 0.5 °C`), boiling pressurized water (`> 165 °C`), `compressor_isentropic_efficiency < 0.3`, condensing temperature within 3 K of the refrigerant's critical point, evaporator or condenser terminal temperature crosses (`ttd_min <= 0`), wet compression either at compressor discharge or at 20 intermediate pressures along the compression path (checked via `tespy.tools.fluid_properties`, catching overhanging dry fluids like `R600` and `R1233zd(E)` that dip into the two-phase dome mid-compression and re-evaporate before discharge), compressor discharge above the refrigerant's CoolProp EOS `T_max`, non-two-phase expansion valve outlet (both 100%-flashed vapor and subcooled liquid, cleanly separated by pinning `T_dew` on the evaporator outlet instead of `evap.ttd_l`), and solver non-convergence.
- Practical engineering warnings flag compressor discharge temperature above 150 °C (common on high-lift `R717`/ammonia), pressure ratio above 8, motor-terminal `cop <= 1.0`, sub-atmospheric evaporator suction (`< 1.01325 bar`), source water exit below 4 °C or evaporator saturation at or below 0 °C (freeze risk without glycol), air-source evaporation below 0 °C (unmodelled frost/defrost), overlapping source/sink temperature glides, and superheat/subcooling approaches tighter than the nominal pinch.
- `electrical_input_kw` divides TESPy's compressor shaft power by `motor_efficiency` (default `0.95`), reporting `cop` (at the motor terminals) and `cycle_cop` (shaft thermodynamic COP) alongside the exact Second-Law `lorenz_cop` computed from the sink and source thermodynamic mean temperatures (`Δh / Δs`, or `null` when glides overlap so `T_mean_sink <= T_mean_source`) and `second_law_efficiency` (`cop / lorenz_cop`, always strictly below `1.0`).
- Tests verify the real TESPy engine against an independent direct-CoolProp (`CoolProp.CoolProp.PropsSI`) enthalpy state-point calculation that bypasses TESPy completely, plus First Law energy conservation, Second Law Carnot bounds, monotonic physical sensitivities, and every refusal and warning path.

## Consequences

- The first `gta doctor` grows by one environment of about 271 MB (24 wheel packages on Python 3.11).
- Steady-state design point only, zero heat-exchanger pressure drop, adiabatic components, single-stage subcritical cycles, and excluded auxiliary pump/fan/defrost loads are documented in `adapter.yaml` `limitations` and Evidence `assumptions`.
- No playbook uses the adapter yet, so the catalog lists it as `wrapped`; a follow-up playbook (`heat-pump-sizing`) will move it to `certified`.
- An engine bump is its own PR: recompile the lock and rerun the independent CoolProp and refusal tests.
