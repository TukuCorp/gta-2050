# TRISK golden chain

The TRISK run reads its CSVs from `tests/golden/pacta/` (`trisk_assets.csv`, `trisk_scenarios.csv`, `financial_features.csv`, `carbon_price.csv`; sources and licences in that folder's README) and the raw result of a PACTA run on the same folder, so one inputs folder serves the whole chain.

| File | Source | Licence |
|---|---|---|
| `transition_stress.input.json` | written by gta: the TRISK run type's inputs over those files; the test adds `pacta_result` (`<PACTA run id>/raw_result.json`), known only at run time | CC0-1.0 |
| `transition_stress.result.json` | trisk.model 2.7.0 in the pinned gta-r-engines image on those files and the PACTA run's matched loan book (CI `docker-adapters`) | CC0-1.0 |
