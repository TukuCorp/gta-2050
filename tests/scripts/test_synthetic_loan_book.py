"""Determinism and pinned R column-header checks for scripts/synthetic_loan_book.py."""

import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "synthetic_loan_book.py"
GOLDEN = ROOT / "tests" / "golden" / "pacta"

EXPECTED_HEADERS: dict[str, list[str]] = {
    # RMI-PACTA/r2dii.data@v0.6.1: data-raw/data_dictionary/loanbook_demo.csv
    "loanbook.csv": [
        "id_loan",
        "id_direct_loantaker",
        "name_direct_loantaker",
        "id_ultimate_parent",
        "name_ultimate_parent",
        "loan_size_outstanding",
        "loan_size_outstanding_currency",
        "loan_size_credit_limit",
        "loan_size_credit_limit_currency",
        "sector_classification_system",
        "sector_classification_direct_loantaker",
        "lei_direct_loantaker",
        "isin_direct_loantaker",
    ],
    # RMI-PACTA/r2dii.data@v0.6.1: data-raw/data_dictionary/abcd_demo.csv
    "assets.csv": [
        "company_id",
        "name_company",
        "lei",
        "sector",
        "technology",
        "production_unit",
        "year",
        "production",
        "emission_factor",
        "plant_location",
        "is_ultimate_owner",
        "emission_factor_unit",
    ],
    # RMI-PACTA/r2dii.data@v0.6.1: data-raw/data_dictionary/scenario_demo_2020.csv
    "scenario.csv": [
        "scenario",
        "sector",
        "technology",
        "region",
        "year",
        "tmsr",
        "smsp",
        "scenario_source",
    ],
    # RMI-PACTA/r2dii.data@v0.6.1: data-raw/data_dictionary/region_isos_demo.csv
    "region_isos.csv": [
        "region",
        "isos",
        "source",
    ],
    # Theia-Finance-Labs/trisk.model@748ef51fd2d25a8e184a128bb7de71a39657ea85:
    # inst/testdata/assets_testdata.csv and R/read_inputs.R (read_production_data)
    "trisk_assets.csv": [
        "company_id",
        "company_name",
        "asset_id",
        "country_iso2",
        "asset_name",
        "production_year",
        "emission_factor",
        "technology",
        "sector",
        "capacity",
        "capacity_factor",
        "production_unit",
    ],
    # Theia-Finance-Labs/trisk.model@748ef51fd2d25a8e184a128bb7de71a39657ea85:
    # inst/testdata/scenarios_testdata.csv and R/read_inputs.R (read_scenario_data)
    "trisk_scenarios.csv": [
        "scenario",
        "scenario_type",
        "scenario_geography",
        "sector",
        "technology",
        "scenario_year",
        "price_unit",
        "scenario_price",
        "pathway_unit",
        "scenario_pathway",
        "technology_type",
        "scenario_capacity_factor",
        "country_iso2_list",
        "scenario_provider",
    ],
    # Theia-Finance-Labs/trisk.model@748ef51fd2d25a8e184a128bb7de71a39657ea85:
    # inst/testdata/financial_features_testdata.csv and R/read_inputs.R (read_financial_data)
    "financial_features.csv": [
        "company_id",
        "pd",
        "net_profit_margin",
        "debt_equity_ratio",
        "volatility",
    ],
    # Theia-Finance-Labs/trisk.model@748ef51fd2d25a8e184a128bb7de71a39657ea85:
    # inst/testdata/ngfs_carbon_price_testdata.csv and R/read_inputs.R (read_carbon_data)
    "carbon_price.csv": [
        "year",
        "model",
        "scenario",
        "scenario_geography",
        "variable",
        "unit",
        "carbon_tax",
    ],
}


def _csv_bytes(folder: Path) -> dict[str, bytes]:
    return {
        path.name: path.read_bytes()
        for path in sorted(folder.iterdir())
        if path.is_file() and path.suffix == ".csv"
    }


def test_script_is_deterministic_and_matches_golden_fixtures(tmp_path: Path) -> None:
    run1 = tmp_path / "run1"
    run2 = tmp_path / "run2"
    run1.mkdir()
    run2.mkdir()

    subprocess.run([sys.executable, str(SCRIPT), str(run1)], check=True)
    subprocess.run([sys.executable, str(SCRIPT), str(run2)], check=True)

    first = _csv_bytes(run1)
    second = _csv_bytes(run2)
    golden = _csv_bytes(GOLDEN)

    assert set(first) == set(EXPECTED_HEADERS)
    assert first == second
    assert first == golden


def test_golden_csvs_match_pinned_r_column_headers() -> None:
    for filename, expected in EXPECTED_HEADERS.items():
        path = GOLDEN / filename
        assert path.is_file(), f"missing golden fixture {filename}"
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            header = next(reader)
            rows = list(reader)
        assert header == expected, f"{filename}: header mismatch"
        assert rows, f"{filename}: expected at least one data row"
