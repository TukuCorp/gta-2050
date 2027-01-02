"""`python -m gta_pandapipes run|version`, the adapter CLI contract in spec/README.md."""

from gta_pandapipes import gas_conversion, kit

kit.cli(
    prog="gta_pandapipes",
    run_types=["gas_conversion"],
    engine_version=gas_conversion.VERSION,
    assumptions=gas_conversion.ASSUMPTIONS,
    run=lambda inputs: kit.Outcome(*gas_conversion.run(inputs)),
)
