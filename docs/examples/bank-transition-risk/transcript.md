# Transcript: a scripted run of the bank-transition-risk playbook over `gta serve`

### Call `start_run`

```
{
 "adapter": "pacta",
 "run_type": "loanbook_alignment",
 "inputs": {
  "loanbook": "loanbook.csv",
  "asset_level_production": "assets.csv",
  "scenario": "scenario.csv",
  "region_isos": "region_isos.csv",
  "target_scenario": "synthetic_transition"
 }
}
```

### Result

```
{"run_id": "run_8a72ca5f447731c469e6e470e9649298", "status": "running"}
```

### Call `get_run_status`

```
{
 "run_id": "run_8a72ca5f447731c469e6e470e9649298"
}
```

### Result

```
{"run_id": "run_8a72ca5f447731c469e6e470e9649298", "status": "succeeded"}
```

### Call `get_run_result`

```
{
 "run_id": "run_8a72ca5f447731c469e6e470e9649298"
}
```

### Result

```
{"schema_version": "0.1", "evidence_id": "run_8a72ca5f447731c469e6e470e9649298", "entity": {"normalized_result": {"target_scenario": "synthetic_transition", "region": "global", "start_year": 2025, "target_year": 2030, "total_loans": 20, "matched_loans": 20, "matched_loan_share": 1, "technologies": [{"sector": "automotive", "technology": "electric", "projected_share": 0.441442936786476, "target_share": 0.385638620047485, "aligned": true}, {"sector": "automotive", "technology": "hybrid", "projected_share": 0.157552382329547, "target_share": 0.211700121245464, "aligned": false}, {"sector": "automotive", "technology": "ice", "projected_share": 0.401004680883977, "target_share": 0.402661258707051, "aligned": true}, {"sector": "power", "technology": "coalcap", "projected_share": 0.257503841560894, "target_share": 0.232929262144194, "aligned": false}, {"sector": "power", "technology": "gascap", "projected_share": 0.185645723142279, "target_share": 0.187922811651841, "aligned": true}, {"sector": "power", "technology": "hydrocap", "projected_share": 0.0939919752723644, "target_share": 0.122139157728413, "aligned": false}, {"sector": "power", "technology": "renewablescap", "projected_share": 0.462858460024463, "target_share": 0.457008768475552, "aligned": true}], "aligned_sectors": [], "misaligned_sectors": ["automotive", "power"]}, "raw_result": {"path": "raw_result.json", "sha256": "17c1ab1f38ba0acd4a2355edb3b8aadc442e88a3508974cb4f0a674450e5037b", "media_type": "application/json"}}, "activity": {"run_id": "run_8a72ca5f447731c469e6e470e9649298", "run_type": "loanbook_alignment", "adapter": {"name": "pacta", "version": "0.1.0", "origin": "built-in", "content_hash": "c09a7d22a11801a261c5988acb0dc0ce2d4ea1da34d184d6794d26f4c944ae0f"}, "engine": {"name": "r2dii.analysis (PACTA for Banks)", "version": "0.5.3"}, "started_at": "2026-12-22T03:35:31.429Z", "ended_at": "2026-12-22T03:35:33.013Z", "status": "succeeded"}, "agent": {"software": {"name": "gta-2050", "version": "0.1.0a1"}
… (2079 more characters cut)
```

### Call `start_run`

```
{
 "adapter": "trisk",
 "run_type": "transition_stress",
 "inputs": {
  "pacta_result": "run_8a72ca5f447731c469e6e470e9649298/raw_result.json",
  "assets": "trisk_assets.csv",
  "scenarios": "trisk_scenarios.csv",
  "financial_features": "financial_features.csv",
  "carbon_price": "carbon_price.csv",
  "baseline_scenario": "synthetic_baseline",
  "target_scenario": "synthetic_transition",
  "carbon_price_model": "synthetic_carbon_tax"
 }
}
```

### Result

```
{"run_id": "run_c4dc0ee743ff130250413ebd5e7bfdd3", "status": "queued"}
```

### Call `get_run_status`

```
{
 "run_id": "run_c4dc0ee743ff130250413ebd5e7bfdd3"
}
```

### Result

```
{"run_id": "run_c4dc0ee743ff130250413ebd5e7bfdd3", "status": "succeeded"}
```

### Call `get_run_result`

```
{
 "run_id": "run_c4dc0ee743ff130250413ebd5e7bfdd3"
}
```

### Result

```
{"schema_version": "0.1", "evidence_id": "run_c4dc0ee743ff130250413ebd5e7bfdd3", "entity": {"normalized_result": {"baseline_scenario": "synthetic_baseline", "target_scenario": "synthetic_transition", "carbon_price_model": "synthetic_carbon_tax", "shock_year": 2030, "term": 1, "lgd": 0.45, "currency": "USD", "total_exposure": 49820000, "covered_exposure": 49820000, "portfolio": {"expected_loss_baseline": 67851.7705227174, "expected_loss_shock": 603099.6672111, "expected_loss_change": 535247.896688382, "pd_baseline": 0.00302652975256333, "pd_shock": 0.0269012742410946, "pd_change": 0.0238747444885313}, "sectors": [{"sector": "automotive", "expected_loss_baseline": 18008.2054997766, "expected_loss_shock": 13327.3664211675, "expected_loss_change": -4680.83907860911, "pd_baseline": 0.00251370819371533, "pd_shock": 0.00186032473773974, "pd_change": -0.000653383455975588, "exposure": 15920000}, {"sector": "power", "expected_loss_baseline": 49843.5650229407, "expected_loss_shock": 589772.300789932, "expected_loss_change": 539928.735766992, "pd_baseline": 0.00326735922798694, "pd_shock": 0.038660917783673, "pd_change": 0.0353935585556861, "exposure": 33900000}]}, "raw_result": {"path": "raw_result.json", "sha256": "3a20a33dd1278cc45b8a4b5f278e3e92da6399ced9df0684c8b8f54003039559", "media_type": "application/json"}}, "activity": {"run_id": "run_c4dc0ee743ff130250413ebd5e7bfdd3", "run_type": "transition_stress", "adapter": {"name": "trisk", "version": "0.1.0", "origin": "built-in", "content_hash": "e4775fe9a16023665c042df416018fe02abe4866929f94962209f81339162a42"}, "engine": {"name": "trisk.model (TRISK)", "version": "2.7.0"}, "started_at": "2026-12-22T03:35:33.480Z", "ended_at": "2026-12-22T03:35:34.958Z", "status": "succeeded"}, "agent": {"software": {"name": "gta-2050", "version": "0.1.0a1"}}, "used": [{"role": "inputs", "sha256": "7f9e236f4cec1c4253a1558fb8aabddf7c27e5a33edda791c58470e40f27a954", "media_type": "application/json", "path": "runs/run_c4dc0ee743ff130250413ebd5
… (2630 more characters cut)
```

### Call `render_report`

```
{
 "run_ids": [
  "run_8a72ca5f447731c469e6e470e9649298",
  "run_c4dc0ee743ff130250413ebd5e7bfdd3"
 ],
 "title": "Bank transition risk: align with PACTA, stress with TRISK",
 "answer": "A script, not an AI agent, ran the bank-transition-risk playbook on its example inputs.\npacta loanbook_alignment: target_scenario = synthetic_transition, region = global, start_year = 2025, target_year = 2030, total_loans = 20, matched_loans = 20, matched_loan_share = 1\ntrisk transition_stress: baseline_scenario = synthetic_baseline, target_scenario = synthetic_transition, carbon_price_model = synthetic_carbon_tax, shock_year = 2030, term = 1, lgd = 0.45, currency = USD, total_exposure = 49820000, covered_exposure = 49820000, portfolio.expected_loss_baseline = 67851.7705227174, portfolio.expected_loss_shock = 603099.6672111, portfolio.expected_loss_change = 535247.896688382, portfolio.pd_baseline = 0.00302652975256333, portfolio.pd_shock = 0.0269012742410946, portfolio.pd_change = 0.0238747444885313"
}
```

### Result

```
{"path": "<data root>/reports/report_81319dc87a64202e7518a33e6038d031.html", "crate": "<data root>/reports/report_81319dc87a64202e7518a33e6038d031.crate"}
```
