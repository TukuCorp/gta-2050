# Transcript: a scripted run of the grid-n1-security playbook over `gta serve`

### Call `run_playbook`

```
{
 "playbook": "grid-n1-security",
 "inputs": [
  {
   "buses": "buses.csv",
   "lines": "lines.csv",
   "nominal_kv": 110,
   "frequency_hz": 50,
   "slack_bus": "north",
   "voltage_min_pu": 0.95,
   "voltage_max_pu": 1.05
  }
 ]
}
```

### Result

```
{"run_id": "run_ad399aabe9dc74ac635c8400d97210d3", "status": "running"}
```

### Call `get_run_status`

```
{
 "run_id": "run_ad399aabe9dc74ac635c8400d97210d3"
}
```

### Result

```
{"run_id": "run_ad399aabe9dc74ac635c8400d97210d3", "status": "succeeded", "playbook": {"name": "grid-n1-security", "status": "succeeded", "step": 1, "steps": 1, "run_ids": ["run_ad399aabe9dc74ac635c8400d97210d3"]}}
```

### Call `get_run_result`

```
{
 "run_id": "run_ad399aabe9dc74ac635c8400d97210d3"
}
```

### Result

```
{"schema_version": "0.1", "evidence_id": "run_ad399aabe9dc74ac635c8400d97210d3", "entity": {"normalized_result": {"n1_secure": false, "buses": 7, "outages_tested": 8, "outages_secure": 2, "violation_counts": {"islanded": 1, "thermal": 2, "undervoltage": 5}, "intact_grid": {"violations": [], "max_loading_pct": 68.2282, "max_loading_line": "north-hill", "min_voltage_pu": 0.956191, "max_voltage_pu": 1.0, "cut_off_buses": [], "lost_load_mw": 0.0}, "insecure_outages": [{"outage": "north-hill", "violations": ["thermal", "undervoltage"], "max_loading_pct": 128.3845, "max_loading_line": "north-dale", "min_voltage_pu": 0.854045, "max_voltage_pu": 1.0, "cut_off_buses": [], "lost_load_mw": 0.0}, {"outage": "hill-mill", "violations": ["undervoltage"], "max_loading_pct": 99.2833, "max_loading_line": "port-quay", "min_voltage_pu": 0.916304, "max_voltage_pu": 1.0, "cut_off_buses": [], "lost_load_mw": 0.0}, {"outage": "port-quay", "violations": ["undervoltage"], "max_loading_pct": 80.7244, "max_loading_line": "north-hill", "min_voltage_pu": 0.922946, "max_voltage_pu": 1.0, "cut_off_buses": [], "lost_load_mw": 0.0}, {"outage": "quay-dale", "violations": ["undervoltage"], "max_loading_pct": 96.6216, "max_loading_line": "north-hill", "min_voltage_pu": 0.932939, "max_voltage_pu": 1.0, "cut_off_buses": [], "lost_load_mw": 0.0}, {"outage": "north-dale", "violations": ["thermal", "undervoltage"], "max_loading_pct": 121.3056, "max_loading_line": "north-hill", "min_voltage_pu": 0.909361, "max_voltage_pu": 1.0, "cut_off_buses": [], "lost_load_mw": 0.0}, {"outage": "mill-farm", "violations": ["islanded"], "max_loading_pct": 64.5983, "max_loading_line": "north-hill", "min_voltage_pu": 0.959247, "max_voltage_pu": 1.0, "cut_off_buses": ["farm"], "lost_load_mw": 6.0}]}, "raw_result": {"path": "raw_result.json", "sha256": "b629c79439c8a50c65a59e3e5a15557380c33f68bcb83dbacce3677160c2ae06", "media_type": "application/json"}}, "activity": {"run_id": "run_ad399aabe9dc74ac635c8400d97210d3", "run_type":
… (2016 more characters cut)
```

### Call `render_report`

```
{
 "run_ids": [
  "run_ad399aabe9dc74ac635c8400d97210d3"
 ],
 "title": "Grid N-1 security: whether a meshed grid survives losing any one line",
 "answer": "A script, not an AI agent, ran the grid-n1-security playbook on its example inputs.\npandapower-n1 n1_security: n1_secure = False, buses = 7, outages_tested = 8, outages_secure = 2, violation_counts.islanded = 1, violation_counts.thermal = 2, violation_counts.undervoltage = 5, intact_grid.max_loading_pct = 68.2282, intact_grid.max_loading_line = north-hill, intact_grid.min_voltage_pu = 0.956191, intact_grid.max_voltage_pu = 1.0, intact_grid.lost_load_mw = 0.0"
}
```

### Result

```
{"path": "<data root>\\reports\\report_7a74e5b7ad6946f7fc5893b0d4cbbe88.html", "crate": "<data root>\\reports\\report_7a74e5b7ad6946f7fc5893b0d4cbbe88.crate"}
```
