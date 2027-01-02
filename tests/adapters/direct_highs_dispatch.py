"""Independent direct-HiGHS LP solver for storage_dispatch verification (no oemof-solph or pyomo).

Run inside the oemof-solph adapter's own environment so tests stay free of engine dependencies.
"""

import json
import sys
from pathlib import Path
from typing import Any

import highspy  # pyright: ignore[reportMissingImports]

HIGHS: Any = highspy  # pyright: ignore[reportUnknownVariableType]


def solve_direct(payload: dict[str, Any]) -> dict[str, float]:
    load: list[float] = payload["load_kw"]
    rates: list[float] = payload["rates"]
    gen: list[float] | None = payload["generation_kw"]
    e_cap: float = payload["battery_energy_kwh"]
    p_max: float = payload["battery_power_kw"]
    eta_c: float = payload["charge_efficiency"]
    eta_d: float = payload["discharge_efficiency"]
    min_soc: float = payload["min_soc_fraction"] * e_cap
    max_soc: float = payload["max_soc_fraction"] * e_cap
    init_soc: float = payload["initial_soc_fraction"] * e_cap
    loss: float = payload["self_discharge_per_hour"]
    export_price: float = payload["export_price_per_kwh"]
    deg_cost: float = payload["degradation_cost_per_kwh"]
    allow_grid: bool = payload["allow_grid_charging"]

    hours = len(load)
    inf = HIGHS.kHighsInf
    h = HIGHS.Highs()
    h.setOptionValue("output_flag", False)

    # Variable layout per hour t in 0..hours-1:
    #   imp, chg, dis, soc  (4 cols)
    # plus when gen is provided:
    #   g2s, exp, cur       (3 cols)
    stride = 7 if gen is not None else 4
    n_vars = hours * stride
    tie_breaker = 1e-6 * max(max(rates), 1.0)
    deg_obj = deg_cost if deg_cost > 0 else tie_breaker

    costs = [0.0] * n_vars
    lowers = [0.0] * n_vars
    uppers = [inf] * n_vars
    for t in range(hours):
        base = t * stride
        costs[base + 0] = rates[t] if rates[t] > 0 else tie_breaker  # imp
        uppers[base + 1] = p_max  # chg
        costs[base + 2] = deg_obj  # dis
        uppers[base + 2] = p_max
        lowers[base + 3] = init_soc if t == hours - 1 else min_soc  # soc (cyclic at end)
        uppers[base + 3] = init_soc if t == hours - 1 else max_soc
        if gen is not None:
            if export_price > 0:
                costs[base + 5] = -export_price  # exp
            else:
                uppers[base + 5] = 0.0

    h.addCols(n_vars, costs, lowers, uppers, 0, [], [], [])

    row_lower: list[float] = []
    row_upper: list[float] = []
    starts: list[int] = []
    indices: list[int] = []
    values: list[float] = []

    def add_eq(rhs: float, terms: list[tuple[int, float]]) -> None:
        starts.append(len(indices))
        row_lower.append(rhs)
        row_upper.append(rhs)
        for col, coeff in terms:
            indices.append(col)
            values.append(coeff)

    for t in range(hours):
        base = t * stride
        imp, chg, dis, soc = base, base + 1, base + 2, base + 3
        if gen is None:
            # Site balance: imp + dis - chg = load
            add_eq(load[t], [(imp, 1.0), (dis, 1.0), (chg, -1.0)])
        else:
            g2s, exp, cur = base + 4, base + 5, base + 6
            if allow_grid:
                add_eq(load[t], [(imp, 1.0), (g2s, 1.0), (dis, 1.0), (chg, -1.0)])
                add_eq(gen[t], [(g2s, 1.0), (exp, 1.0), (cur, 1.0)])
            else:
                add_eq(load[t], [(imp, 1.0), (g2s, 1.0), (dis, 1.0)])
                add_eq(gen[t], [(g2s, 1.0), (chg, 1.0), (exp, 1.0), (cur, 1.0)])

        # SoC recurrence: soc[t] - (1-loss)*soc[t-1] - eta_c*chg[t] + (1/eta_d)*dis[t] = 0
        if t == 0:
            add_eq((1.0 - loss) * init_soc, [(soc, 1.0), (chg, -eta_c), (dis, 1.0 / eta_d)])
        else:
            prev_soc = (t - 1) * stride + 3
            add_eq(
                0.0,
                [(soc, 1.0), (prev_soc, -(1.0 - loss)), (chg, -eta_c), (dis, 1.0 / eta_d)],
            )

    h.addRows(len(row_lower), row_lower, row_upper, len(indices), starts, indices, values)
    h.run()
    status = h.getModelStatus()
    if status != HIGHS.HighsModelStatus.kOptimal:
        raise RuntimeError(f"direct HiGHS did not reach optimal: {status}")

    sol = list(h.getSolution().col_value)
    imp_vals = [sol[t * stride + 0] for t in range(hours)]
    chg_vals = [sol[t * stride + 1] for t in range(hours)]
    dis_vals = [sol[t * stride + 2] for t in range(hours)]
    exp_vals = [sol[t * stride + 5] for t in range(hours)] if gen is not None else [0.0] * hours
    cur_vals = [sol[t * stride + 6] for t in range(hours)] if gen is not None else [0.0] * hours
    bill = sum(i * r for i, r in zip(imp_vals, rates, strict=True)) - sum(exp_vals) * export_price
    return {
        "optimized_bill": bill,
        "grid_import_kwh": sum(imp_vals),
        "grid_export_kwh": sum(exp_vals),
        "curtailed_kwh": sum(cur_vals),
        "battery_charge_kwh": sum(chg_vals),
        "battery_discharge_kwh": sum(dis_vals),
    }


def main() -> None:
    payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(solve_direct(payload)))


if __name__ == "__main__":
    main()
