"""Single Owner on NLR-PySAM: owner IRR at the offered price, and the price for a target IRR."""

import math
from typing import Any

import PySAM  # pyright: ignore[reportMissingImports]
import PySAM.Singleowner  # pyright: ignore[reportMissingImports]

# PySAM ships no type information; Any keeps strict mode to this one boundary.
ENGINE: Any = PySAM.Singleowner  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
VERSION: str = PySAM.__version__  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]

ASSUMPTIONS = [
    "Tax, debt, depreciation and incentive inputs are SAM's PVWattsSingleOwner defaults",
    "No construction financing cost",
    "Owner IRR is the after-tax project IRR over the whole analysis period",
]


def _execute(inputs: dict[str, Any], generation: list[float], solve_price: bool) -> Any:
    years = inputs["analysis_period_years"]
    model = ENGINE.default("PVWattsSingleOwner")
    model.SystemOutput.gen = generation
    model.SystemOutput.system_capacity = inputs["system_capacity_kw"]
    model.SystemOutput.degradation = [inputs["degradation_per_year"] * 100]
    model.Lifetime.system_use_lifetime_output = 0
    model.FinancialParameters.analysis_period = years
    model.FinancialParameters.construction_financing_cost = 0
    model.SystemCosts.total_installed_cost = inputs["installed_cost"]
    model.SystemCosts.om_capacity = [inputs["om_cost_per_kw_year"]]
    # SAM takes this one per watt. 100 per kW is its own default for solar.
    reserve = inputs["inverter_replacement_cost_per_kw"] / 1000
    model.FinancialParameters.equip1_reserve_cost = reserve
    model.Revenue.ppa_soln_mode = 0 if solve_price else 1
    model.Revenue.ppa_price_input = [inputs["ppa_price_per_kwh"]]
    model.Revenue.ppa_escalation = inputs["ppa_escalation"] * 100
    model.Revenue.flip_target_percent = inputs["target_irr"] * 100
    model.Revenue.flip_target_year = years
    # Solving for a price needs a purchase rate for parasitic load. Generation is never
    # negative here, so nothing is bought and the default rate never enters the result.
    model.ElectricityRates.en_electricity_rates = 1
    model.execute(0)
    return model


def run(
    inputs: dict[str, Any], generation: list[float]
) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """The normalized result, the engine's raw outputs and any warnings."""
    # Keep each model referenced: its Outputs group reads the model's memory and crashes
    # the process once the model is freed.
    offered_model = _execute(inputs, generation, solve_price=False)
    solved_model = _execute(inputs, generation, solve_price=True)
    offered, solved = offered_model.Outputs, solved_model.Outputs
    irr = offered.project_return_aftertax_irr
    has_irr = math.isfinite(irr)
    warnings: list[str] = []
    if not has_irr:
        warnings.append("The cash flows at the offered price have no IRR")
    if not abs(solved.flip_actual_irr - inputs["target_irr"] * 100) <= 0.01:
        raise ValueError(f"the price solver stopped at an IRR of {solved.flip_actual_irr:.3f} %")
    result = {
        "owner_irr": irr / 100 if has_irr else None,
        "ppa_price_for_target_irr_per_kwh": solved.ppa / 100,  # SAM reports cents/kWh
        "target_irr": inputs["target_irr"],
        "annual_generation_kwh": offered.cf_energy_net[1],
        "currency": "USD",
    }
    raw = {"at_offered_price": offered.export(), "at_target_irr": solved.export()}
    return result, raw, warnings
