"""SAM's own wind model for one turbine: hourly kW as JSON. Runs in the pysam adapter's environment.

It reads the inputs the adapter under test got, and shares no code with it. SAM lowers the power
in thin air; windpowerlib moves the power curve's wind speeds.
Usage: python sam_windpower.py <input.json>
"""

import csv
import json
import sys
from pathlib import Path
from typing import Any

import PySAM.Windpower as windpower  # pyright: ignore[reportMissingImports]

WINDPOWER: Any = windpower  # pyright: ignore[reportUnknownVariableType]
inputs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
height = inputs["wind_measurement_height_m"]
with open(inputs["weather"], encoding="utf-8") as file:
    rows = [
        [float(r["temperature_c"]), float(r["pressure_pa"]) / 101325, float(r["wind_speed_m_s"]), 0]
        for r in csv.DictReader(file)
    ]
model = WINDPOWER.new()
model.Resource.wind_resource_model_choice = 0
model.Resource.wind_resource_data = {
    "heights": [height] * 4,
    "fields": [1, 2, 3, 4],  # temperature, pressure, speed, direction
    "data": rows,
}
model.Turbine.assign(
    {
        "wind_resource_shear": inputs["shear_exponent"],
        "wind_turbine_hub_ht": inputs["hub_height_m"],
        "wind_turbine_rotor_diameter": 90,
        "wind_turbine_max_cp": 0.45,
        "wind_turbine_powercurve_windspeeds": inputs["power_curve_wind_speeds_m_s"],
        "wind_turbine_powercurve_powerout": inputs["power_curve_kw"],
    }
)
model.Farm.assign(
    {
        "system_capacity": max(inputs["power_curve_kw"]),
        "wind_farm_wake_model": 0,
        "wind_farm_xCoordinates": [0],
        "wind_farm_yCoordinates": [0],
        "wind_resource_turbulence_coeff": 0.1,
    }
)
for name in dir(model.Losses):
    if name.endswith("_loss"):
        setattr(model.Losses, name, 0)
model.Losses.en_low_temp_cutoff = model.Losses.en_icing_cutoff = 0
model.execute()
print(json.dumps(list(model.Outputs.gen)))
