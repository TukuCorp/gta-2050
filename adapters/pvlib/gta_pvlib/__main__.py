"""`python -m gta_pvlib run|version`, the adapter CLI contract in spec/README.md."""

from gta_pvlib import kit, pv_yield

kit.cli(
    prog="gta_pvlib",
    run_types=["pv_yield"],
    engine_version=pv_yield.VERSION,
    assumptions=pv_yield.ASSUMPTIONS,
    run=lambda inputs: kit.Outcome(*pv_yield.run(inputs), warnings=[]),
)
