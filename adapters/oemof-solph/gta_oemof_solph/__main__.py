"""`python -m gta_oemof_solph run|version`, the adapter CLI contract in spec/README.md."""

from gta_oemof_solph import kit, storage_dispatch

kit.cli(
    prog="gta_oemof_solph",
    run_types=["storage_dispatch"],
    engine_version=storage_dispatch.VERSION,
    assumptions=storage_dispatch.ASSUMPTIONS,
    run=lambda inputs: kit.Outcome(*storage_dispatch.run(inputs)),
)
