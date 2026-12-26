# Transcript: a scripted run of the solar-yield-ppa playbook over `gta serve`

### Call `run_playbook`

```
{
 "playbook": "solar-yield-ppa",
 "inputs": [
  {
   "weather": "weather.epw",
   "dc_capacity_kw": 1200,
   "tilt_deg": 30,
   "azimuth_deg": 180
  },
  {
   "installed_cost": 1400000,
   "ppa_price_per_kwh": 0.1,
   "target_irr": 0.08
  }
 ]
}
```

### Result

```
{"run_id": "run_353f0564c7459f86373dfd71ebcfac3b", "status": "running"}
```

### Call `get_run_status`

```
{
 "run_id": "run_353f0564c7459f86373dfd71ebcfac3b"
}
```

### Result

```
{"run_id": "run_353f0564c7459f86373dfd71ebcfac3b", "status": "succeeded", "playbook": {"name": "solar-yield-ppa", "status": "succeeded", "step": 2, "steps": 2, "run_ids": ["run_353f0564c7459f86373dfd71ebcfac3b", "run_f57e60471a0b7aa975114d0ec4fcc2be"]}}
```

### Call `get_run_result`

```
{
 "run_id": "run_353f0564c7459f86373dfd71ebcfac3b"
}
```

### Result

```
{"schema_version": "0.1", "evidence_id": "run_353f0564c7459f86373dfd71ebcfac3b", "entity": {"normalized_result": {"latitude": 35.0, "longitude": -90.0, "utc_offset_hours": -6.0, "ac_capacity_kw": 1000.0, "annual_generation_kwh": 1527926.5, "monthly_generation_kwh": [106907.9, 116258.6, 129727.8, 140453.7, 149321.3, 148555.2, 137329.4, 140468.7, 137169.4, 123621.2, 102195.6, 95917.7], "specific_yield_kwh_per_kw_dc": 1273.3, "capacity_factor_ac": 0.1744, "peak_kw": 865.251, "plane_of_array_kwh_per_m2": 1604.8}, "raw_result": {"path": "raw_result.json", "sha256": "e7238ca1ccc40fe44a8ca97a68db1497d836929c0e1065c48a55624673fc0bbd", "media_type": "application/json"}}, "activity": {"run_id": "run_353f0564c7459f86373dfd71ebcfac3b", "run_type": "pv_yield", "adapter": {"name": "pvlib", "version": "0.1.0", "origin": "built-in", "content_hash": "bb760974f3b60a61ecc138be9c318ea2973ce1afb213ea88f983d67fa13011e1"}, "engine": {"name": "pvlib", "version": "0.16.1"}, "started_at": "2026-12-26T14:11:18.506Z", "ended_at": "2026-12-26T14:13:17.868Z", "status": "succeeded"}, "agent": {"software": {"name": "gta-2050", "version": "0.1.0a1"}}, "used": [{"role": "inputs", "sha256": "d1cf4e06f609cb8ef31268e30093774ec5ed187e4cc7e35ddb6bc87cb4f2b58f", "media_type": "application/json", "path": "runs/run_353f0564c7459f86373dfd71ebcfac3b/input.json"}, {"role": "weather", "sha256": "074ea09df9c7b8cbe3ec8cca2f75b3e846db4a126a5146ef2e49d1535aebedb5", "media_type": "application/octet-stream", "path": "inputs/074ea09df9c7b8cbe3ec8cca2f75b3e846db4a126a5146ef2e49d1535aebedb5/weather.epw"}], "wasDerivedFrom": [], "assumptions": ["Sunlight values are averages over the hour that ends at the row's hour, as EPW defines them; the sun is placed at the middle of that hour plus sun_time_shift_minutes", "PVWatts DC, inverter and loss equations; Perez sky; SAPM cell temperature for an open rack; glass reflection from the physical model; ground reflectance 0.25", "One plane of modules with a clear view of the sky: n
… (805 more characters cut)
```

### Call `get_run_result`

```
{
 "run_id": "run_f57e60471a0b7aa975114d0ec4fcc2be"
}
```

### Result

```
{"schema_version": "0.1", "evidence_id": "run_f57e60471a0b7aa975114d0ec4fcc2be", "entity": {"normalized_result": {"owner_irr": 0.06372527110863452, "ppa_price_for_target_irr_per_kwh": 0.10435842403482792, "target_irr": 0.08, "annual_generation_kwh": 1527926.4803050018, "currency": "USD"}, "raw_result": {"path": "raw_result.json", "sha256": "e7bd80da0ec0c38ceace7e067bb5e28550936d8353d384734f3ea1fe13e51b6c", "media_type": "application/json"}}, "activity": {"run_id": "run_f57e60471a0b7aa975114d0ec4fcc2be", "run_type": "ppa_single_owner", "adapter": {"name": "pysam", "version": "0.1.0", "origin": "built-in", "content_hash": "cccfca3c47dc536e2602daa4f31f52532658cf89c750a48639b7e999bb534da4"}, "engine": {"name": "PySAM (NLR-PySAM)", "version": "8.0.0"}, "started_at": "2026-12-26T14:13:17.896Z", "ended_at": "2026-12-26T14:13:41.106Z", "status": "succeeded"}, "agent": {"software": {"name": "gta-2050", "version": "0.1.0a1"}}, "used": [{"role": "inputs", "sha256": "b5ee1bd158d071de8b0d5547cbbab21efd4a1df2484974330a8aad3fe765b90e", "media_type": "application/json", "path": "runs/run_f57e60471a0b7aa975114d0ec4fcc2be/input.json"}, {"role": "generation_profile", "sha256": "e7238ca1ccc40fe44a8ca97a68db1497d836929c0e1065c48a55624673fc0bbd", "media_type": "application/json", "path": "runs/run_353f0564c7459f86373dfd71ebcfac3b/raw_result.json"}], "wasDerivedFrom": ["run_353f0564c7459f86373dfd71ebcfac3b"], "assumptions": ["Tax, debt, depreciation and incentive inputs are SAM's PVWattsSingleOwner defaults", "No construction financing cost", "Owner IRR is the after-tax project IRR over the whole analysis period"], "warnings": [], "methodology": [{"name": "SAM Single Owner financial model", "url": "https://sam.nlr.gov"}], "limitations_note": "These numbers are model estimates, not investment, financial or engineering advice. They depend on the engine and the inputs shown, and must be validated before any decision. Single Owner model only; partnership flips and sale-leasebacks are not cove
… (88 more characters cut)
```

### Call `render_report`

```
{
 "run_ids": [
  "run_353f0564c7459f86373dfd71ebcfac3b",
  "run_f57e60471a0b7aa975114d0ec4fcc2be"
 ],
 "title": "Solar yield to PPA price: hourly generation with pvlib, price with PySAM",
 "answer": "A script, not an AI agent, ran the solar-yield-ppa playbook on its example inputs.\npvlib pv_yield: latitude = 35.0, longitude = -90.0, utc_offset_hours = -6.0, ac_capacity_kw = 1000.0, annual_generation_kwh = 1527926.5, specific_yield_kwh_per_kw_dc = 1273.3, capacity_factor_ac = 0.1744, peak_kw = 865.251, plane_of_array_kwh_per_m2 = 1604.8\npysam ppa_single_owner: owner_irr = 0.06372527110863452, ppa_price_for_target_irr_per_kwh = 0.10435842403482792, target_irr = 0.08, annual_generation_kwh = 1527926.4803050018, currency = USD"
}
```

### Result

```
{"path": "<data root>\\reports\\report_7dcc5af95720a768459dc39117bdbaca.html", "crate": "<data root>\\reports\\report_7dcc5af95720a768459dc39117bdbaca.crate"}
```
