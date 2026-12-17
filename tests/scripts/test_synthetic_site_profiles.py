"""The synthetic site profiles script creates missing folders and matches the golden CSVs."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "synthetic_site_profiles.py"
GOLDEN = ROOT / "tests" / "golden" / "reopt-api"


def test_synthetic_site_profiles_creates_output_dir_and_matches_golden(tmp_path: Path) -> None:
    out = tmp_path / "nested" / "profiles"

    subprocess.run([sys.executable, str(SCRIPT), str(out)], check=True)

    for name in ("load_8760_kw.csv", "tou_rates_8760.csv"):
        assert (out / name).read_bytes() == (GOLDEN / name).read_bytes()
