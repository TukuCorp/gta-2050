"""`python -m gta_windpowerlib run|version`, the adapter CLI contract in spec/README.md."""

from gta_windpowerlib import kit, wind_yield

kit.cli(
    prog="gta_windpowerlib",
    run_types=["wind_yield"],
    engine_version=wind_yield.VERSION,
    assumptions=wind_yield.ASSUMPTIONS,
    run=lambda inputs: kit.Outcome(*wind_yield.run(inputs)),
)
