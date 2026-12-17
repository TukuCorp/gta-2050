"""Q-006: apply the DEC-016 category filter and the automatable rubric checks.

Usage: python -X utf8 research/spikes/ost_funnel.py REVIEWED.json SHORTLIST.json
"""

import collections
import json
import sys
from pathlib import Path

d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
CUTOFF = "2025-11-14"
WHOLE = {
    "Energy Systems",
    "Renewable Energy",
    "Energy Storage",
    "Emissions",
    "Industrial Ecology",
}
SUBS = {
    ("Sustainable Development", "Sustainable Investment"),
    ("Consumption", "Buildings and Heating"),
    ("Consumption", "Mobility and Transportation"),
    ("Consumption", "Production and Industry"),
    ("Climate Change", "Integrated Assessment and Climate Policy"),
}
PERMISSIVE = {
    "mit",
    "apache-2.0",
    "bsd-3-clause",
    "bsd-2-clause",
    "isc",
    "mpl-2.0",
    "cc0-1.0",
    "unlicense",
    "zlib",
    "bsl-1.0",
}
COPYLEFT = {
    "gpl-3.0",
    "gpl-2.0",
    "agpl-3.0",
    "lgpl-3.0",
    "lgpl-2.1",
    "epl-2.0",
    "eupl-1.2",
    "cc-by-4.0",
    "cc-by-sa-4.0",
}


def lic(p):
    return (p["repo_license"] or "none").lower()


kept = [
    p for p in d if p["category"] in WHOLE or (p["category"], p["sub_category"]) in SUBS
]
alive = [
    p for p in kept if (p["repo_pushed_at"] or "") >= CUTOFF and not p["repo_archived"]
]
team = [p for p in alive if (p["committers_last_year"] or 0) > 2]
licensed = [p for p in team if lic(p) in PERMISSIVE | COPYLEFT]
permissive = [p for p in licensed if lic(p) in PERMISSIVE]

print("reviewed", len(d))
print("category filter", len(kept))
print("pushed in last 12 months, not archived", len(alive))
print(">2 committers in last year", len(team))
print("open licence (permissive, copyleft or CC)", len(licensed))
print("  of which permissive", len(permissive))
print(
    "by category after all filters:",
    collections.Counter(p["category"] for p in licensed).most_common(),
)
print(
    "licences in category filter:",
    collections.Counter(lic(p) for p in kept).most_common(12),
)
print(
    "committers_last_year missing:",
    sum(p["committers_last_year"] is None for p in alive),
)
Path(sys.argv[2]).write_text(json.dumps(licensed), encoding="utf-8")
