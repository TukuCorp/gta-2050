"""`gta --skill` prints the creator guide an agent follows to build a mod (#88)."""

import os
import re
import subprocess
import sys

from typer.testing import CliRunner

from hub.cli import SKILL, app
from hub.loader import SPEC, spec_schema

LCOE = SPEC.parent / "docs" / "examples" / "mods" / "lcoe"


def guide() -> str:
    return SKILL.read_text(encoding="utf-8")


def test_gta_skill_prints_the_guide() -> None:
    result = CliRunner().invoke(app, ["--skill"])

    assert result.exit_code == 0, result.output
    assert result.output == guide()


def test_gta_skill_prints_the_guide_when_its_output_is_captured() -> None:
    """Windows encodes captured output in the system code page, which lacks an arrow (#46)."""
    result = subprocess.run(
        [sys.executable, "-c", "from hub.cli import app; app()", "--skill"],
        env={**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"},
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr.decode("cp1252")[-300:]
    assert result.stdout == SKILL.read_bytes()


def test_the_guide_says_mods_are_unsandboxed() -> None:
    text = guide()

    assert "not sandboxed" in text and "ADR 0006" in text


def test_the_lcoe_example_has_every_file_the_guide_lays_out() -> None:
    layout = re.search(r"## Layout\n\n```\n(.*?)```", guide(), re.DOTALL)
    assert layout, "the guide has no Layout block"
    paths = [line.strip() for line in layout[1].splitlines()[1:] if line.strip()]

    assert paths
    for path in paths:
        concrete = path.replace("<name>", "lcoe").replace("<run_type>", "lcoe")
        assert (LCOE / concrete).is_file(), concrete


def test_the_guide_names_every_required_manifest_and_run_output_field() -> None:
    text = guide()
    required = spec_schema("adapter")["required"] + spec_schema("run-output")["required"]

    missing = [field for field in required if f"`{field}" not in text]

    assert not missing, missing
