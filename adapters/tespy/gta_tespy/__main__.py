"""`python -m gta_tespy run|version`, the adapter CLI contract in spec/README.md."""

from gta_tespy import heat_pump, kit

kit.cli(
    prog="gta_tespy",
    run_types=["heat_pump_design"],
    engine_version=heat_pump.VERSION,
    assumptions=heat_pump.ASSUMPTIONS,
    run=lambda inputs: kit.Outcome(*heat_pump.run(inputs)),
)
