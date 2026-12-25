"""The `onsite_ppa` run type: gta inputs to a REopt job, and REopt's results to gta's result."""

import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

HOURS = 8760
# Fields the API echoes that are not the caller's to keep (ADR 0004): a gateway key and an id.
ECHOED = {"api_key", "user_uuid"}


def _series(path: str, column: str) -> list[float]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != [column]:
            raise ValueError(f"{Path(path).name} needs one column named {column}")
        series = [float(row[column]) for row in reader]
    if len(series) != HOURS:
        raise ValueError(f"{Path(path).name} needs {HOURS} hourly values, got {len(series)}")
    if not all(math.isfinite(v) and v >= 0 for v in series):
        raise ValueError(f"{Path(path).name} values must be finite and not negative")
    return series


def request(inputs: dict[str, Any]) -> dict[str, Any]:
    """The REopt v3 job for these inputs, which the hub staged with schema defaults filled in."""
    return {
        "Site": {"latitude": inputs["latitude"], "longitude": inputs["longitude"]},
        "ElectricLoad": {
            "loads_kw": _series(inputs["load_profile"], "load_kw"),
            "year": inputs["load_year"],
        },
        "ElectricTariff": {
            "tou_energy_rates_per_kwh": _series(inputs["tou_rates"], "rate_per_kwh"),
            "monthly_demand_rates": [inputs["monthly_demand_rate_per_kw"]] * 12,
            "wholesale_rate": inputs["export_rate_per_kwh"],
        },
        "PV": {
            "installed_cost_per_kw": inputs["pv_installed_cost_per_kw"],
            "max_kw": inputs["pv_max_kw"],
        },
        "ElectricStorage": {
            "installed_cost_per_kwh": inputs["storage_installed_cost_per_kwh"],
            "installed_cost_per_kw": inputs["storage_installed_cost_per_kw"],
        },
        "Financial": {
            "third_party_ownership": True,
            "owner_discount_rate_fraction": inputs["owner_discount_rate"],
            "offtaker_discount_rate_fraction": inputs["offtaker_discount_rate"],
            "analysis_years": inputs["analysis_years"],
        },
    }


@dataclass(frozen=True)
class Result:
    engine_version: str
    normalized: dict[str, Any]
    assumptions: list[str]
    warnings: list[str]


def result(response: dict[str, Any]) -> Result:
    """gta's result from an optimal job; a ValueError carrying REopt's errors otherwise."""
    if response.get("status") != "optimal":
        errors = json.dumps(response.get("messages", {}).get("errors", {}))
        raise ValueError(f"REopt finished with status {response.get('status')!r}: {errors}")
    outputs, used = response["outputs"], response["inputs"]
    pv, storage, finance = outputs["PV"], outputs["ElectricStorage"], outputs["Financial"]
    payment = finance["annualized_payment_to_third_party"]
    pv_kwh = pv["year_one_energy_produced_kwh"]
    terms = used["Financial"]
    owner, offtaker = (
        terms["owner_discount_rate_fraction"],
        terms["offtaker_discount_rate_fraction"],
    )
    engine = f"API v{response['api_version']}, REopt.jl {response['reopt_version']}"
    return Result(
        engine_version=engine,
        normalized={
            "pv_kw": pv["size_kw"],
            "pv_installed_cost": round(pv["size_kw"] * used["PV"]["installed_cost_per_kw"], 2),
            "storage_kw": storage["size_kw"],
            "storage_kwh": storage["size_kwh"],
            "year_one_pv_kwh": pv_kwh,
            "annual_payment_to_owner": payment,
            "implied_ppa_price_per_kwh": round(payment / pv_kwh, 4) if pv_kwh else None,
            "offtaker_npv": finance["npv"],
            "analysis_years": terms["analysis_years"],
            "currency": "USD",
        },
        assumptions=[
            "Hourly load and time-of-use energy rates from the staged files; flat demand charge",
            f"Two-party ownership: owner discount rate {owner:.1%}, offtaker {offtaker:.1%},"
            f" {terms['analysis_years']} years",
            "REopt's default electricity cost escalation"
            f" {terms['elec_cost_escalation_rate_fraction']:.2%} a year",
            "Incentives, tax, degradation and O&M are REopt's defaults for the site",
        ],
        warnings=[
            "Implied PPA price is the annual payment divided by year-one PV output,"
            " not a contract price",
            *(f"REopt: {k}: {v}" for k, v in response["messages"]["warnings"].items()),
        ],
    )


def scrub(value: Any) -> Any:
    """The response without the fields it echoes, at any depth."""
    if isinstance(value, dict):
        items = cast(dict[str, Any], value).items()
        return {k: scrub(v) for k, v in items if k not in ECHOED}
    if isinstance(value, list):
        return [scrub(v) for v in cast(list[Any], value)]
    return value
