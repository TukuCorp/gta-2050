"""Q-006: download reviewed OpenSustain.tech projects from the ecosyste.ms API (CC-BY-SA-4.0).

Usage: python -X utf8 research/spikes/ost_fetch.py OUT.json
Keeps committer counts only, never names or emails.
"""

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

KEEP = (
    "id",
    "name",
    "url",
    "description",
    "category",
    "sub_category",
    "language",
    "score",
    "keywords",
)
REPO_KEEP = ("pushed_at", "license", "archived", "stargazers_count", "full_name")
out, page = [], 1
while True:
    url = f"https://ost.ecosyste.ms/api/v1/projects?reviewed=true&per_page=100&page={page}"
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": "gta-research"}),
            timeout=120,
        ) as r:
            batch = json.load(r)
    except urllib.error.HTTPError as err:
        print("stop at page", page, err.code)
        break
    if not batch:
        break
    for p in batch:
        row = {k: p.get(k) for k in KEEP}
        repo = p.get("repository") or {}
        row.update({f"repo_{k}": repo.get(k) for k in REPO_KEEP})
        commits = p.get("commits") or {}
        row["committers_last_year"] = len(commits.get("past_year_committers") or [])
        row["total_committers"] = commits.get("total_committers")
        out.append(row)
    print(page, len(out), flush=True)
    page += 1
    time.sleep(0.5)
Path(sys.argv[1]).write_text(json.dumps(out), encoding="utf-8")
