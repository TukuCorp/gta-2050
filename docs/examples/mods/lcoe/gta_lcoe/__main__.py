"""`python -m gta_lcoe run|version`: the gta adapter CLI contract (spec/README.md).

Standard library only, so the adapter's lock file is empty and its environment builds offline.
"""

import hashlib
import json
import sys
from pathlib import Path

VERSION = "0.1.0"


def lcoe(inputs: dict[str, float]) -> dict[str, float]:
    """Discounted cost over discounted energy, with each year's flows at the year's end."""
    rate, years = inputs["discount_rate"], int(inputs["life_years"])
    factor = sum((1 + rate) ** -year for year in range(1, years + 1))
    cost = inputs["capital_cost"] + inputs["annual_operating_cost"] * factor
    energy = inputs["annual_energy_kwh"] * factor
    return {"lcoe_per_kwh": cost / energy, "discounted_cost": cost, "discounted_energy_kwh": energy}


def main() -> None:
    if sys.argv[1] == "version":
        print(json.dumps({"engine_version": VERSION}))
        return
    args = dict(zip(sys.argv[2::2], sys.argv[3::2], strict=True))
    inputs = json.loads(Path(args["--input"]).read_text(encoding="utf-8"))
    result = lcoe(inputs)
    raw = json.dumps(result, indent=2).encode()
    (Path(args["--out"]) / "raw_result.json").write_bytes(raw)
    output = {
        "schema_version": "0.1",
        "status": "succeeded",
        "engine_version": VERSION,
        "normalized_result": result,
        "raw_result": {
            "path": "raw_result.json",
            "sha256": hashlib.sha256(raw).hexdigest(),
            "media_type": "application/json",
        },
        "assumptions": [
            f"{inputs['life_years']} years at a {inputs['discount_rate']:.1%} discount rate",
            "costs and energy fall at the end of each year",
        ],
        "warnings": [],
    }
    print(json.dumps(output))


if __name__ == "__main__":
    main()
