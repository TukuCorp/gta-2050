"""The built wheel finds its contracts, built-ins, playbooks and views outside a checkout (#93)."""

import importlib.util
import json
import os
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Runs in a folder outside the checkout, with only the unpacked wheel ahead of site-packages.
PROBE = """
import json, sys
from pathlib import Path
import hub
from hub import evidence
from hub.loader import PLAYBOOKS, discover_parts, spec_schema
from hub.report import VIEW
parts = discover_parts(Path(sys.argv[1]))
print(json.dumps({
    "hub": hub.__file__,
    "adapters": {name: a.origin for name, a in parts.adapters.items()},
    "stubs": parts.stubs,
    "schema": "properties" in spec_schema("run-output"),
    "playbooks": sorted(p.name for p in PLAYBOOKS.iterdir()),
    "version": evidence.version(),
    "view": str(VIEW) if VIEW.is_file() else None,
}))
"""


def build_wheel(out: Path) -> Path:
    # CI's venv has pip; the uv-made local venv has none, so uv builds there.
    if importlib.util.find_spec("pip"):
        command = [sys.executable, "-m", "pip", "wheel", "--no-deps", "-q", "-w", str(out), "."]
    else:
        command = ["uv", "build", "--wheel", "-q", "-o", str(out)]
    subprocess.run(command, cwd=ROOT, check=True, timeout=300)
    [wheel] = out.glob("*.whl")
    return wheel


def test_an_installed_wheel_loads_the_built_ins(tmp_path: Path) -> None:
    site = tmp_path / "site"
    with zipfile.ZipFile(build_wheel(tmp_path / "dist")) as wheel:
        assert [n for n in wheel.namelist() if "__pycache__" in n or n.endswith(".pyc")] == []
        wheel.extractall(site)
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | {"PYTHONPATH": str(site)}

    proc = subprocess.run(
        [sys.executable, "-c", PROBE, str(tmp_path / "data")],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert proc.returncode == 0, proc.stderr
    found = json.loads(proc.stdout)
    assert Path(found["hub"]).is_relative_to(site)
    built_in = {p.parent.name: "built-in" for p in (ROOT / "adapters").glob("*/adapter.yaml")}
    assert found["adapters"] == built_in
    assert found["stubs"] == []
    assert found["schema"] is True
    assert found["playbooks"] == sorted(p.name for p in (ROOT / "playbooks").iterdir())
    project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
    assert found["version"] == project["version"]
    assert found["view"] is not None and Path(found["view"]).is_relative_to(site)
