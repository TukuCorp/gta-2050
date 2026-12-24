# Bank transition risk: align with PACTA, stress with TRISK

Use this when a bank analyst asks how a corporate loan book compares against a climate transition scenario and what a late, sudden transition shock would do to probability of default and expected loss. Run one step at a time with the gta tools; each run's Evidence links back to the runs it used, so the report shows the path you actually took.

**As a fixed chain:** once you have the inputs, `run_playbook` with `bank-transition-risk` runs steps 2 and 3 in this order. `inputs` is two objects: PACTA's inputs, then TRISK's without `pacta_result`, which the chain sets. Poll `get_run_status` with the returned run id until `playbook` is no longer `running`. If it succeeded, go to step 4 with the `run_ids` it lists. If it stopped, explain its `error` as steps 2 and 3 say and never report a failed run: at its `step` 2 PACTA succeeded, so report the PACTA run alone; at its `step` 1 there is nothing to report.

## 1. Ask for what the runs need
- Four PACTA CSV files in the user's inputs folder: `loanbook`, `asset_level_production`, `scenario` and `region_isos`, plus the `target_scenario` name to test against.
- Four TRISK CSV files in the user's inputs folder: `assets`, `scenarios`, `financial_features` and `carbon_price`, plus the `baseline_scenario` and `target_scenario` names.
- Optional TRISK inputs if the user wants non-default values: `carbon_price_model` (default `no_carbon_tax`), `shock_year` (default 2030) and `lgd` (default 0.45).

Read `describe_run_type` for `pacta` `loanbook_alignment` and for `trisk` `transition_stress` before starting either run, and keep every other input at its default unless the user gives a value.

## 2. Align the loan book with PACTA
Start `pacta` `loanbook_alignment`. Both adapters run in Docker, so poll `get_run_status` until the run finishes (the timeout is 900 seconds).

```json pacta loanbook_alignment
{
  "loanbook": "loanbook.csv",
  "asset_level_production": "assets.csv",
  "scenario": "scenario.csv",
  "region_isos": "region_isos.csv",
  "target_scenario": "synthetic_transition"
}
```

If the run fails because no loan matched a company in `asset_level_production` (only exact name matches count), explain that to the user and stop; do not start TRISK. Otherwise, from `get_run_result`, note the run id, `matched_loans`, `total_loans`, `matched_loan_share`, `aligned_sectors`, `misaligned_sectors` and each item in `technologies` (`sector`, `technology`, `projected_share`, `target_share` and `aligned`).

## 3. Stress-test matched loans with TRISK
Start `trisk` `transition_stress` on PACTA's matched loan book by passing `<PACTA run id>/raw_result.json` as `pacta_result` (the run id already starts with `run_`), along with the TRISK CSVs, `baseline_scenario`, `target_scenario` and any optional inputs the user gave. Poll `get_run_status` until the run finishes (the timeout is 1,800 seconds).

```json trisk transition_stress
{
  "pacta_result": "run_0123456789abcdef0123456789abcdef/raw_result.json",
  "assets": "trisk_assets.csv",
  "scenarios": "trisk_scenarios.csv",
  "financial_features": "financial_features.csv",
  "carbon_price": "carbon_price.csv",
  "baseline_scenario": "synthetic_baseline",
  "target_scenario": "synthetic_transition",
  "carbon_price_model": "synthetic_carbon_tax"
}
```

If TRISK fails because it could not price any company PACTA matched, or because the matched loans use more than one currency, report the PACTA run alone and explain why TRISK stopped. Otherwise, from `get_run_result`, note `portfolio` (`pd_baseline`, `pd_shock`, `pd_change`, `expected_loss_baseline`, `expected_loss_shock` and `expected_loss_change`), `sectors`, `covered_exposure`, `total_exposure` and `currency`.

## 4. Report both runs
Call `render_report` with both run ids, a short title and a plain answer: how many loans matched and their share of outstanding value, which sectors are aligned or misaligned, the portfolio `pd_change` and `expected_loss_change` in `currency`, and `covered_exposure` versus `total_exposure`. Then tell the user:
- PACTA covers only the PACTA sectors (power, automotive, oil and gas, coal, steel, cement, aviation); other loans are left out.
- Alignment depends on the loan-to-company match; only exact name matches count, and unmatched loans are reported, not estimated.
- TRISK models transition risk only; physical climate risk is out of scope.
- TRISK covers only loans PACTA matched to a company; loans whose company TRISK cannot price (missing asset, scenario or financial data, or a Merton-incompatible balance sheet) are left out and reported.
- Results depend heavily on the shock year and the scenario pair; gta ships only synthetic examples, so the user supplies the scenario, asset-level production, region, financial feature and carbon price files, including any licensed scenarios.
- Probability-of-default shifts come from a Merton-style model on company financials, not from the bank's internal rating models, and expected loss applies one loss-given-default to every loan.
