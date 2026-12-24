"""`python -m gta_pandapower_n1 run|version`, the adapter CLI contract in spec/README.md."""

from gta_pandapower_n1 import kit, security

kit.cli(
    prog="gta_pandapower_n1",
    run_types=["n1_security"],
    engine_version=security.VERSION,
    assumptions=security.ASSUMPTIONS,
    run=lambda inputs: kit.Outcome(*security.run(inputs)),
)
