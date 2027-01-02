# Transcript: a scripted run of the solar-storage-dispatch playbook over `gta serve`

### Call `run_playbook`

```
{
 "playbook": "solar-storage-dispatch",
 "inputs": [
  {
   "weather": "weather.epw",
   "dc_capacity_kw": 600,
   "tilt_deg": 30,
   "azimuth_deg": 180
  },
  {
   "load_profile": "load_8760_kw.csv",
   "tariff": "tou_rates_8760.csv",
   "battery_energy_kwh": 1000,
   "battery_power_kw": 250,
   "export_price_per_kwh": 0.03,
   "degradation_cost_per_kwh": 0.01
  }
 ]
}
```

### Result

```
{"run_id": "run_91f5f1329688559079dc2f5fc543b7d4", "status": "running"}
```

### Call `get_run_status`

```
{
 "run_id": "run_91f5f1329688559079dc2f5fc543b7d4"
}
```

### Result

```
{"run_id": "run_91f5f1329688559079dc2f5fc543b7d4", "status": "succeeded", "playbook": {"name": "solar-storage-dispatch", "status": "succeeded", "step": 2, "steps": 2, "run_ids": ["run_91f5f1329688559079dc2f5fc543b7d4", "run_3a676d86774f4a8a007f27a8f09e3dfd"]}}
```

### Call `get_run_result`

```
{
 "run_id": "run_91f5f1329688559079dc2f5fc543b7d4"
}
```

### Result

```
{"schema_version": "0.1", "evidence_id": "run_91f5f1329688559079dc2f5fc543b7d4", "entity": {"normalized_result": {"latitude": 35.0, "longitude": -90.0, "utc_offset_hours": -6.0, "ac_capacity_kw": 500.0, "annual_generation_kwh": 763963.2, "monthly_generation_kwh": [53453.9, 58129.3, 64863.9, 70226.8, 74660.6, 74277.6, 68664.7, 70234.3, 68584.7, 61810.6, 51097.8, 47958.9], "specific_yield_kwh_per_kw_dc": 1273.3, "capacity_factor_ac": 0.1744, "peak_kw": 432.626, "plane_of_array_kwh_per_m2": 1604.8}, "raw_result": {"path": "raw_result.json", "sha256": "784bb630622b4686111f3cf6c202573fd99995446da0cf6a905e2ef3a082bb23", "media_type": "application/json"}}, "activity": {"run_id": "run_91f5f1329688559079dc2f5fc543b7d4", "run_type": "pv_yield", "adapter": {"name": "pvlib", "version": "0.1.0", "origin": "built-in", "content_hash": "fba3107c5deeefc944945df8290199b6cc4be0f38f7eaa1cb7283159469162eb"}, "engine": {"name": "pvlib", "version": "0.16.1"}, "started_at": "2027-01-02T01:30:12.787Z", "ended_at": "2027-01-02T01:31:39.299Z", "status": "succeeded"}, "agent": {"software": {"name": "gta-2050", "version": "0.1.0a1"}}, "used": [{"role": "inputs", "sha256": "dca61b96da366c3a5ad30443d702d2a9c85d291ad5656f9457ac8148085813cb", "media_type": "application/json", "path": "runs/run_91f5f1329688559079dc2f5fc543b7d4/input.json"}, {"role": "weather", "sha256": "074ea09df9c7b8cbe3ec8cca2f75b3e846db4a126a5146ef2e49d1535aebedb5", "media_type": "application/octet-stream", "path": "inputs/074ea09df9c7b8cbe3ec8cca2f75b3e846db4a126a5146ef2e49d1535aebedb5/weather.epw"}], "wasDerivedFrom": [], "assumptions": ["Sunlight values are averages over the hour that ends at the row's hour, as EPW defines them; the sun is placed at the middle of that hour plus sun_time_shift_minutes", "PVWatts DC, inverter and loss equations; Perez sky; SAPM cell temperature for an open rack; glass reflection from the physical model; ground reflectance 0.25", "One plane of modules with a clear view of the sky: no row-to-row 
… (792 more characters cut)
```

### Call `get_run_result`

```
{
 "run_id": "run_3a676d86774f4a8a007f27a8f09e3dfd"
}
```

### Result

```
{"schema_version": "0.1", "evidence_id": "run_3a676d86774f4a8a007f27a8f09e3dfd", "entity": {"normalized_result": {"annual_load_kwh": 1966398.5, "annual_generation_kwh": 763963.2, "baseline_bill": 160138.88, "optimized_bill": 129683.56, "annual_bill_savings": 30455.33, "annual_degradation_cost": 2383.67, "net_annual_savings": 28071.65, "monthly_bill_savings": [2696.38, 2340.71, 2609.25, 2571.05, 2623.93, 2524.5, 2532.32, 2580.89, 2393.7, 2689.4, 2517.57, 2375.64], "grid_import_kwh": 1235772.2, "grid_export_kwh": 7585.3, "curtailed_kwh": 0.0, "battery_charge_kwh": 264119.0, "battery_discharge_kwh": 238367.4, "equivalent_full_cycles": 238.37, "self_consumption_ratio": 0.9901, "solver": "HiGHS 1.16.1"}, "raw_result": {"path": "raw_result.json", "sha256": "017a0f4f120624afaacf195999e9f94f31d67e8710c6a6d4a18972963e6dad4c", "media_type": "application/json"}}, "activity": {"run_id": "run_3a676d86774f4a8a007f27a8f09e3dfd", "run_type": "storage_dispatch", "adapter": {"name": "oemof-solph", "version": "0.1.0", "origin": "built-in", "content_hash": "9ca71d0d5ce19ba60a49b02fcae337be477ef417cb0bda7a532e8d2151a165e0"}, "engine": {"name": "oemof-solph", "version": "0.6.7"}, "started_at": "2027-01-02T01:31:39.325Z", "ended_at": "2027-01-02T01:33:34.811Z", "status": "succeeded"}, "agent": {"software": {"name": "gta-2050", "version": "0.1.0a1"}}, "used": [{"role": "inputs", "sha256": "1e273a5e0f29c876428aea720a9b73e64aa2b74e9d28c72585481c6d2dad3472", "media_type": "application/json", "path": "runs/run_3a676d86774f4a8a007f27a8f09e3dfd/input.json"}, {"role": "load_profile", "sha256": "059a7bbff8a8fb95359ac1b9be5256934b293318ade69746955c5e710a48e176", "media_type": "text/csv", "path": "inputs/059a7bbff8a8fb95359ac1b9be5256934b293318ade69746955c5e710a48e176/load_8760_kw.csv"}, {"role": "tariff", "sha256": "d41b1535aebdcedd3318c2a383d60382cace62c71887e45d873aa095d80b8022", "media_type": "text/csv", "path": "inputs/d41b1535aebdcedd3318c2a383d60382cace62c71887e45d873aa095d80b8022/tou_rates_8
… (2067 more characters cut)
```

### Call `render_report`

```
{
 "run_ids": [
  "run_91f5f1329688559079dc2f5fc543b7d4",
  "run_3a676d86774f4a8a007f27a8f09e3dfd"
 ],
 "title": "Solar and battery dispatch: hourly yield with pvlib, optimal dispatch with oemof-solph",
 "answer": "A script, not an AI agent, ran the solar-storage-dispatch playbook on its example inputs.\npvlib pv_yield: latitude = 35.0, longitude = -90.0, utc_offset_hours = -6.0, ac_capacity_kw = 500.0, annual_generation_kwh = 763963.2, specific_yield_kwh_per_kw_dc = 1273.3, capacity_factor_ac = 0.1744, peak_kw = 432.626, plane_of_array_kwh_per_m2 = 1604.8\noemof-solph storage_dispatch: annual_load_kwh = 1966398.5, annual_generation_kwh = 763963.2, baseline_bill = 160138.88, optimized_bill = 129683.56, annual_bill_savings = 30455.33, annual_degradation_cost = 2383.67, net_annual_savings = 28071.65, grid_import_kwh = 1235772.2, grid_export_kwh = 7585.3, curtailed_kwh = 0.0, battery_charge_kwh = 264119.0, battery_discharge_kwh = 238367.4, equivalent_full_cycles = 238.37, self_consumption_ratio = 0.9901, solver = HiGHS 1.16.1"
}
```

### Result

```
{"path": "<data root>\\reports\\report_3f9906958f066524b2215e6bc74a381e.html", "crate": "<data root>\\reports\\report_3f9906958f066524b2215e6bc74a381e.crate"}
```
