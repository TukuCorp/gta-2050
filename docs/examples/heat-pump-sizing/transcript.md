# Transcript: a scripted run of the heat-pump-sizing playbook over `gta serve`

### Call `run_playbook`

```
{
 "playbook": "heat-pump-sizing",
 "inputs": [
  {
   "heat_output_kw": 2000,
   "source_in_c": 20,
   "source_out_c": 12,
   "sink_in_c": 50,
   "sink_out_c": 75,
   "refrigerant": "R290"
  }
 ]
}
```

### Result

```
{"run_id": "run_3eec90a84ead1123e1424ba5ccb393fb", "status": "running"}
```

### Call `get_run_status`

```
{
 "run_id": "run_3eec90a84ead1123e1424ba5ccb393fb"
}
```

### Result

```
{"run_id": "run_3eec90a84ead1123e1424ba5ccb393fb", "status": "succeeded", "playbook": {"name": "heat-pump-sizing", "status": "succeeded", "step": 1, "steps": 1, "run_ids": ["run_3eec90a84ead1123e1424ba5ccb393fb"]}}
```

### Call `get_run_result`

```
{
 "run_id": "run_3eec90a84ead1123e1424ba5ccb393fb"
}
```

### Result

```
{"schema_version": "0.1", "evidence_id": "run_3eec90a84ead1123e1424ba5ccb393fb", "entity": {"normalized_result": {"refrigerant": "R290", "source_fluid": "Water", "heat_output_kw": 2000.0, "evaporator_heat_kw": 1225.1452, "compressor_shaft_power_kw": 774.8548, "electrical_input_kw": 815.6366, "cop": 2.45207, "cycle_cop": 2.58113, "lorenz_cop": 7.23524, "second_law_efficiency": 0.33891, "evaporating_temp_c": 7.0, "condensing_temp_c": 80.0, "evaporator_pressure_bar": 5.84218, "condenser_pressure_bar": 31.31884, "pressure_ratio": 5.36081, "compressor_discharge_c": 99.0474, "refrigerant_mass_flow_kg_s": 7.59498, "source_mass_flow_kg_s": 36.59653, "sink_mass_flow_kg_s": 19.11821, "evaporator_min_pinch_k": 5.0, "condenser_min_pinch_k": 5.0}, "raw_result": {"path": "raw_result.json", "sha256": "669feec70a393edf4ef54bf6d5e587af5e30dbe582c2114ff09dde2302ebee2f", "media_type": "application/json"}}, "activity": {"run_id": "run_3eec90a84ead1123e1424ba5ccb393fb", "run_type": "heat_pump_design", "adapter": {"name": "tespy", "version": "0.1.0", "origin": "built-in", "content_hash": "b72601ad2a595be16a21bc0c6aa7aefd564e3cd8b8ea041661587d941fd12d65"}, "engine": {"name": "tespy", "version": "0.12.2"}, "started_at": "2027-01-02T03:10:15.229Z", "ended_at": "2027-01-02T03:11:35.797Z", "status": "succeeded"}, "agent": {"software": {"name": "gta-2050", "version": "0.1.0a1"}}, "used": [{"role": "inputs", "sha256": "b41479d51624d78b74b2c98198c1afa977505959da46808b19088b6c70a48f80", "media_type": "application/json", "path": "runs/run_3eec90a84ead1123e1424ba5ccb393fb/input.json"}], "wasDerivedFrom": [], "assumptions": ["Single-stage subcritical vapor-compression heat pump solved at one steady-state design point.", "Zero pressure drop across the evaporator and condenser (pr1 = pr2 = 1.0); adiabatic components.", "Sink water (and water heat source, when selected) is modelled as pressurized liquid at 10 bar; air heat source is dry air at 1.01325 bar.", "Electrical input equals TESPy compressor sh
… (1202 more characters cut)
```

### Call `render_report`

```
{
 "run_ids": [
  "run_3eec90a84ead1123e1424ba5ccb393fb"
 ],
 "title": "Heat pump sizing: thermodynamic COP and electrical demand for process or district heat",
 "answer": "A script, not an AI agent, ran the heat-pump-sizing playbook on its example inputs.\ntespy heat_pump_design: refrigerant = R290, source_fluid = Water, heat_output_kw = 2000.0, evaporator_heat_kw = 1225.1452, compressor_shaft_power_kw = 774.8548, electrical_input_kw = 815.6366, cop = 2.45207, cycle_cop = 2.58113, lorenz_cop = 7.23524, second_law_efficiency = 0.33891, evaporating_temp_c = 7.0, condensing_temp_c = 80.0, evaporator_pressure_bar = 5.84218, condenser_pressure_bar = 31.31884, pressure_ratio = 5.36081, compressor_discharge_c = 99.0474, refrigerant_mass_flow_kg_s = 7.59498, source_mass_flow_kg_s = 36.59653, sink_mass_flow_kg_s = 19.11821, evaporator_min_pinch_k = 5.0, condenser_min_pinch_k = 5.0"
}
```

### Result

```
{"path": "<data root>\\reports\\report_fb13a80d85e0340ae65394926a08675d.html", "crate": "<data root>\\reports\\report_fb13a80d85e0340ae65394926a08675d.crate"}
```
