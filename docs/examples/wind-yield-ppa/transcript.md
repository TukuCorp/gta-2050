# Transcript: a scripted run of the wind-yield-ppa playbook over `gta serve`

### Call `run_playbook`

```
{
 "playbook": "wind-yield-ppa",
 "inputs": [
  {
   "weather": "wind_8760.csv",
   "wind_measurement_height_m": 80,
   "air_measurement_height_m": 80,
   "hub_height_m": 100,
   "power_curve_wind_speeds_m_s": [
    3,
    4,
    5,
    6,
    7,
    8,
    9,
    10,
    11,
    12,
    13,
    25
   ],
   "power_curve_kw": [
    25,
    100,
    250,
    450,
    720,
    1080,
    1500,
    1850,
    1980,
    2000,
    2000,
    2000
   ],
   "turbines": 5,
   "losses_pct": 15
  },
  {
   "installed_cost": 16000000,
   "om_cost_per_kw_year": 40,
   "degradation_per_year": 0,
   "ppa_price_per_kwh": 0.06,
   "target_irr": 0.08
  }
 ]
}
```

### Result

```
{"run_id": "run_cc4a48e0f311557fd631e737ba961457", "status": "running"}
```

### Call `get_run_status`

```
{
 "run_id": "run_cc4a48e0f311557fd631e737ba961457"
}
```

### Result

```
{"run_id": "run_cc4a48e0f311557fd631e737ba961457", "status": "succeeded", "playbook": {"name": "wind-yield-ppa", "status": "succeeded", "step": 2, "steps": 2, "run_ids": ["run_cc4a48e0f311557fd631e737ba961457", "run_678c34bb1ed9d917313f2c956aa9c984"]}}
```

### Call `get_run_result`

```
{
 "run_id": "run_cc4a48e0f311557fd631e737ba961457"
}
```

### Result

```
{"schema_version": "0.1", "evidence_id": "run_cc4a48e0f311557fd631e737ba961457", "entity": {"normalized_result": {"capacity_kw": 10000, "annual_generation_kwh": 31191934.9, "monthly_generation_kwh": [2837549.6, 2861816.7, 2325847.3, 2680174.4, 2134296.4, 2218529.8, 3021209.3, 2264131.1, 2257805.9, 2647955.0, 2811784.4, 3130835.0], "capacity_factor": 0.3561, "peak_kw": 8500.0, "mean_hub_wind_speed_m_s": 6.976, "mean_hub_air_density_kg_m3": 1.2232}, "raw_result": {"path": "raw_result.json", "sha256": "5e3292b87fa17b364e6ae058bdf4ab1f2c0632efee4d772fa2425f46de668c53", "media_type": "application/json"}}, "activity": {"run_id": "run_cc4a48e0f311557fd631e737ba961457", "run_type": "wind_yield", "adapter": {"name": "windpowerlib", "version": "0.1.0", "origin": "built-in", "content_hash": "06bbcd3d4fdf2050277cb02b1764c3c5a92a3917f654fd7c0a86680456229794"}, "engine": {"name": "windpowerlib", "version": "0.2.2"}, "started_at": "2026-12-26T14:11:18.397Z", "ended_at": "2026-12-26T14:12:35.944Z", "status": "succeeded"}, "agent": {"software": {"name": "gta-2050", "version": "0.1.0a1"}}, "used": [{"role": "inputs", "sha256": "e3df8de8dffdfe09a4693ac37799424668241a2858ed07156e2ba95b58b3e109", "media_type": "application/json", "path": "runs/run_cc4a48e0f311557fd631e737ba961457/input.json"}, {"role": "weather", "sha256": "97ab3fc2cf3965d3e8f384e6ef9e8bf33526e281c355da1607faf68c76bf5cee", "media_type": "text/csv", "path": "inputs/97ab3fc2cf3965d3e8f384e6ef9e8bf33526e281c355da1607faf68c76bf5cee/wind_8760.csv"}], "wasDerivedFrom": [], "assumptions": ["Wind speed at the hub follows the power law with one shear exponent for every hour", "Air density at the hub from the measured pressure, falling 1/8 hPa per metre, and the measured temperature, falling 6.5 C per km", "The power curve holds for air of 1.225 kg/m3; its wind speeds are adjusted to each hour's air density (Svenningsen, 2010). Outside the curve the turbine stands still", "Every turbine sees the same wind; wakes, downtime and ele
… (750 more characters cut)
```

### Call `get_run_result`

```
{
 "run_id": "run_678c34bb1ed9d917313f2c956aa9c984"
}
```

### Result

```
{"schema_version": "0.1", "evidence_id": "run_678c34bb1ed9d917313f2c956aa9c984", "entity": {"normalized_result": {"owner_irr": 0.07853091272523761, "ppa_price_for_target_irr_per_kwh": 0.06018467711767367, "target_irr": 0.08, "annual_generation_kwh": 31191934.907653, "currency": "USD"}, "raw_result": {"path": "raw_result.json", "sha256": "ced50b79c1c150f00612babc61b63fc534a284526c6e0e3f0bebc95151b43dcf", "media_type": "application/json"}}, "activity": {"run_id": "run_678c34bb1ed9d917313f2c956aa9c984", "run_type": "ppa_single_owner", "adapter": {"name": "pysam", "version": "0.1.0", "origin": "built-in", "content_hash": "cccfca3c47dc536e2602daa4f31f52532658cf89c750a48639b7e999bb534da4"}, "engine": {"name": "PySAM (NLR-PySAM)", "version": "8.0.0"}, "started_at": "2026-12-26T14:12:35.993Z", "ended_at": "2026-12-26T14:13:09.224Z", "status": "succeeded"}, "agent": {"software": {"name": "gta-2050", "version": "0.1.0a1"}}, "used": [{"role": "inputs", "sha256": "b6591a49b58dcf962afa5cfbdfa4f8828861d581e93c6c981a2b554215e48719", "media_type": "application/json", "path": "runs/run_678c34bb1ed9d917313f2c956aa9c984/input.json"}, {"role": "generation_profile", "sha256": "5e3292b87fa17b364e6ae058bdf4ab1f2c0632efee4d772fa2425f46de668c53", "media_type": "application/json", "path": "runs/run_cc4a48e0f311557fd631e737ba961457/raw_result.json"}], "wasDerivedFrom": ["run_cc4a48e0f311557fd631e737ba961457"], "assumptions": ["Tax, debt, depreciation and incentive inputs are SAM's PVWattsSingleOwner defaults", "No construction financing cost", "Owner IRR is the after-tax project IRR over the whole analysis period"], "warnings": [], "methodology": [{"name": "SAM Single Owner financial model", "url": "https://sam.nlr.gov"}], "limitations_note": "These numbers are model estimates, not investment, financial or engineering advice. They depend on the engine and the inputs shown, and must be validated before any decision. Single Owner model only; partnership flips and sale-leasebacks are not covered
… (85 more characters cut)
```

### Call `render_report`

```
{
 "run_ids": [
  "run_cc4a48e0f311557fd631e737ba961457",
  "run_678c34bb1ed9d917313f2c956aa9c984"
 ],
 "title": "Wind yield to PPA price: hourly generation with windpowerlib, price with PySAM",
 "answer": "A script, not an AI agent, ran the wind-yield-ppa playbook on its example inputs.\nwindpowerlib wind_yield: capacity_kw = 10000, annual_generation_kwh = 31191934.9, capacity_factor = 0.3561, peak_kw = 8500.0, mean_hub_wind_speed_m_s = 6.976, mean_hub_air_density_kg_m3 = 1.2232\npysam ppa_single_owner: owner_irr = 0.07853091272523761, ppa_price_for_target_irr_per_kwh = 0.06018467711767367, target_irr = 0.08, annual_generation_kwh = 31191934.907653, currency = USD"
}
```

### Result

```
{"path": "<data root>\\reports\\report_8fc9c0f74ec35617a551f8b156f124a3.html", "crate": "<data root>\\reports\\report_8fc9c0f74ec35617a551f8b156f124a3.crate"}
```
