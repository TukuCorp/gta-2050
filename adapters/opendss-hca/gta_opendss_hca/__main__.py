"""`python -m gta_opendss_hca run|version`, the adapter CLI contract in spec/README.md."""

from gta_opendss_hca import hca, kit

kit.cli(
    prog="gta_opendss_hca",
    run_types=["node_hosting_capacity"],
    engine_version=hca.VERSION,
    assumptions=hca.ASSUMPTIONS,
    run=lambda inputs: kit.Outcome(*hca.run(inputs)),
)
