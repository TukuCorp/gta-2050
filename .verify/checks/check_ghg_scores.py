"""Check that catalog.csv follows from scores.yaml, and that the GHG scores match the note."""

import csv
import datetime
import io
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts import catalog  # noqa: E402

REBUILT = datetime.date(2026, 12, 23)
EXPECTED = {
    "SBTi Temperature Alignment tool": "10",
    "pymrio": "9",
    "GHGPy": "",  # non-commercial licence, so no score
    "eCalc": "8",
    "bonsai_ipcc": "8",
    "useeior (Cornerstone fork)": "7",
    "CityCatalyst": "6",
    "Kausal Paths": "6",
}

raw = catalog.CATALOG.read_text(encoding="utf-8")
table = list(csv.DictReader(io.StringIO(raw)))
tools = [catalog.Tool(r["name"], r["url"], r["category"]) for r in table]
found = {
    catalog.key(r["url"]): catalog.Facts(
        r["licence"],
        r["last_commit"],
        int(r["authors_12_months"]) if r["authors_12_months"] else None,
    )
    for r in table
}
judged = yaml.safe_load(catalog.SCORES.read_text(encoding="utf-8"))
again = catalog.rows(tools, judged, found, REBUILT)
out = io.StringIO(newline="")
writer = csv.DictWriter(out, again[0].keys(), lineterminator="\n")
writer.writeheader()
writer.writerows(again)
assert out.getvalue() == raw, "catalog.csv is not what rows() writes from scores.yaml"

scores = {r["name"]: r["score"] for r in table}
for name, score in EXPECTED.items():
    assert scores[name] == score, f"{name}: catalog says {scores[name]}, expected {score}"
note = (ROOT / "research/2026-12-23_v03-ghg-engines.md").read_text(encoding="utf-8")
assert "inventory engine: `pymrio`, 9." in note, "the note and the catalog disagree on pymrio"
print(f"rows={len(table)} ghg_scores={len(EXPECTED)}")
