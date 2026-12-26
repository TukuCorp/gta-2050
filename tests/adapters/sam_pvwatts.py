"""SAM's own PVWatts on an EPW file: hourly kW as JSON. Runs in the pysam adapter's environment.

SAM reads the file itself, so nothing here is shared with the adapter under test.
Usage: python sam_pvwatts.py <file.epw> <dc kW> <tilt> <azimuth>
"""

import json
import sys
from typing import Any

import PySAM.Pvwattsv8 as pvwatts  # pyright: ignore[reportMissingImports]

path, capacity, tilt, azimuth = sys.argv[1], *map(float, sys.argv[2:])
PVWATTS: Any = pvwatts  # pyright: ignore[reportUnknownVariableType]
model = PVWATTS.new()
model.SolarResource.solar_resource_file = path
model.SystemDesign.assign(
    {
        "system_capacity": capacity,
        "tilt": tilt,
        "azimuth": azimuth,
        "dc_ac_ratio": 1.2,
        "inv_eff": 96,
        "losses": 14,
        "module_type": 0,
        "array_type": 0,
        "gcr": 0.01,  # rows so far apart that none shades another, as pvlib assumes
    }
)
model.execute()
print(json.dumps(list(model.Outputs.gen)))
