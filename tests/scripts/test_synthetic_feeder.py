"""The bundled synthetic feeder is exactly what scripts/synthetic_feeder.py writes, and it
holds no OpenDSS command that reads files or runs programs (design review S7)."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "synthetic_feeder.py"
BUNDLED = ROOT / "adapters" / "opendss-hca" / "feeders" / "synthetic_25bus.dss"


def test_bundled_feeder_matches_the_script(tmp_path: Path) -> None:
    out = tmp_path / "feeder.dss"
    subprocess.run([sys.executable, str(SCRIPT), str(out)], check=True)
    assert out.read_bytes() == BUNDLED.read_bytes()


@pytest.mark.parametrize("feeder", sorted(BUNDLED.parent.glob("*.dss")), ids=lambda p: p.stem)
def test_feeder_uses_only_safe_commands(feeder: Path) -> None:
    # An allowlist, so Redirect, Compile, System, Export and the like all fail it; `New` and
    # `Set` can still read files through `file=` and `Datapath`, so those are refused too.
    # The adapter accepts any bundled feeder, so every one is checked.
    text = feeder.read_text(encoding="utf-8")
    verbs = {
        line.split()[0].lower()
        for line in text.splitlines()
        if line.strip() and not line.startswith("!")
    }
    assert verbs == {"clear", "new", "set", "calcvoltagebases"}
    assert "file=" not in text.lower() and "datapath" not in text.lower()
