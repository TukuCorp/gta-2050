"""Rebuild catalog/catalog.csv: every listed tool, its health, licence, status and score (ADR 0030).

Usage: python -X utf8 scripts/catalog.py [--latest]
Names, links and categories come from the curated OpenSustain.tech list (CC-BY-4.0), at the commit
in catalog/list-commit.txt. --latest moves to the list's newest commit (the monthly job, ADR 0032).
Health and licence come from each project's own git repository. catalog/scores.yaml holds what a
person judged. A run takes about ten minutes and needs only git and the network.
"""

import argparse
import csv
import datetime
import os
import re
import subprocess
import tempfile
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog" / "catalog.csv"
SCORES = ROOT / "catalog" / "scores.yaml"
LIST_REPO = "https://github.com/protontypes/open-sustainable-technology"
LIST_COMMIT = ROOT / "catalog" / "list-commit.txt"
# DEC-016's transition categories: whole headings, then single sub-headings of the others.
CATEGORIES = {
    "Energy Systems",
    "Renewable Energy",
    "Energy Storage",
    "Emissions",
    "Industrial Ecology",
    "Sustainable Development / Sustainable Investment",
    "Consumption / Buildings and Heating",
    "Consumption / Mobility and Transportation",
    "Consumption / Production and Industry",
    "Climate Change / Integrated Assessment and Climate Policy",
}
ENTRY = re.compile(r"- \[(?P<name>.+?)\]\((?P<url>https://[^\s)]+)\)")
JUDGED = ("interface", "synthetic_data", "flagship_fit", "runtime_cost")
LICENCE_FILE = re.compile(r"(un)?licen[cs]e|copying", re.IGNORECASE)
REVIEW = "review"  # no licence file, or one this script cannot name; a person must read it
# A phrase that names each licence. The GNU texts name each other, so only their titles count.
TITLES = {
    "gnu affero general public license version 3": "AGPL-3.0",
    "gnu lesser general public license version 3": "LGPL-3.0",
    "gnu lesser general public license version 2.1": "LGPL-2.1",
    "gnu general public license version 3": "GPL-3.0",
    "gnu general public license version 2": "GPL-2.0",
    "apache license version 2.0": "Apache-2.0",
    "mozilla public license version 2.0": "MPL-2.0",
    "eclipse public license - v 2.0": "EPL-2.0",
    "european union public licence v. 1.2": "EUPL-1.2",
    "cc0 1.0 universal": "CC0-1.0",
    "attribution 4.0 international": "CC-BY-4.0",
}
PHRASES = {
    "permission is hereby granted, free of charge, to any person obtaining a copy": "MIT",
    "permission to use, copy, modify, and/or distribute this software for any purpose": "ISC",
    "this is free and unencumbered software released into the public domain": "Unlicense",
}
PERMISSIVE = {
    *PHRASES.values(),
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "CC-BY-4.0",
    "CC0-1.0",
    "MPL-2.0",
}
CANDIDATE = 10  # Q-006: a score that makes a tool a candidate for wrapping
MAX_LOSS = 0.1  # a rebuild that loses more than this has lost its sources, not found news
GIT_TIMEOUT = 180
# Never prompt for a login: a private or deleted repository must fail, not wait.
GIT_ENV = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}


@dataclass(frozen=True)
class Tool:
    name: str
    url: str
    category: str


@dataclass(frozen=True)
class Facts:
    """What a repository says about itself. Authors are only counted, never stored."""

    licence: str = ""
    last_commit: str = ""
    authors: int | None = None


def key(url: str) -> str:
    """One spelling per repository, to compare links."""
    return url.lower().rstrip("/").removesuffix(".git")


def year_before(day: datetime.date) -> str:
    return (day - datetime.timedelta(days=365)).isoformat()


def listed(text: str) -> list[Tool]:
    """The list's entries in the transition categories."""
    tools: list[Tool] = []
    heading = sub = ""
    for line in text.splitlines():
        if line.startswith("## "):
            heading, sub = line[3:].strip(), ""
        elif line.startswith("### "):
            sub = line[4:].strip()
        elif entry := ENTRY.match(line):
            category = f"{heading} / {sub}" if sub else heading
            if heading in CATEGORIES or category in CATEGORIES:
                tools.append(Tool(entry["name"], entry["url"], category))
    return tools


def licence(texts: Iterable[str]) -> str:
    """The SPDX id the licence files agree on, or REVIEW."""
    found: set[str] = set()
    for text in texts:
        flat = " ".join(re.sub(r"[,#*=_]", " ", text).lower().split())
        titles = [spdx for title, spdx in TITLES.items() if title in flat[:400]]
        whole = " ".join(text.lower().split())
        found |= {*titles[:1], *(spdx for phrase, spdx in PHRASES.items() if phrase in whole)}
        if "redistribution and use in source and binary forms" in whole:
            found.add("BSD-3-Clause" if "endorse or promote" in whole else "BSD-2-Clause")
    if any(spdx.startswith("LGPL") for spdx in found):  # the LGPL ships beside the GPL's text
        found = {spdx for spdx in found if not spdx.startswith("GPL")}
    return found.pop() if len(found) == 1 else REVIEW


def _git(*args: str) -> str:
    done = subprocess.run(
        ["git", "-c", "credential.helper=", *args],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=os.environ | GIT_ENV,
        timeout=GIT_TIMEOUT,
        check=True,
    )
    return done.stdout


def read_list(commit: str) -> tuple[str, str]:
    """The curated list at a commit (or HEAD), and that commit's full id."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as repo:
        _git("init", "--quiet", "--bare", repo)
        _git("-C", repo, "fetch", "--quiet", "--depth=1", "--", LIST_REPO, commit)
        text = _git("-C", repo, "show", "FETCH_HEAD:README.md")
        return text, _git("-C", repo, "rev-parse", "FETCH_HEAD").strip()


def facts(url: str, today: datetime.date) -> Facts:
    """Read a repository's last commit, authors in the last 12 months and licence, or nothing if
    it cannot be cloned. The clone holds commits only; git fetches the licence file on demand."""
    since = year_before(today)
    clone = ("clone", "--quiet", "--bare", "--single-branch", "--no-tags", "--filter=tree:0")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        recent = f"--shallow-since={since}"
        for number, depth in enumerate((recent, "--depth=1", recent)):
            repo = str(Path(scratch, str(number)))
            try:
                _git(*clone, depth, "--", url, repo)
                last = _git("-C", repo, "log", "-1", "--format=%cs").strip()
                emails = _git("-C", repo, "log", f"--since={since}", "--format=%ae").lower()
                files = _git("-C", repo, "ls-tree", "--name-only", "HEAD").splitlines()
                names = [name for name in files if LICENCE_FILE.match(name)]
                texts = [_git("-C", repo, "show", f"HEAD:{name}") for name in names]
            except (subprocess.SubprocessError, OSError):
                continue  # a repository with no commit in 12 months refuses --shallow-since
            if depth != recent and last > since:
                continue  # not dormant, so the first clone failed some other way: try it again
            people = {email for email in emails.splitlines() if "[bot]" not in email}
            return Facts(licence(texts), last, len(people))
    return Facts()


def score(judged: dict[str, Any], found: Facts, today: datetime.date) -> int | None:
    """The DEC-016 total out of 12, or None while any part of it is unknown."""
    if found.authors is None or found.licence == REVIEW or not all(k in judged for k in JUDGED):
        return None
    recent = found.last_commit >= year_before(today)
    alive = 0 if not recent else 2 if found.authors > 2 else 1
    return alive + (2 if found.licence in PERMISSIVE else 1) + sum(judged[k] for k in JUDGED)


def built_in() -> dict[str, tuple[str, str]]:
    """Each built-in adapter's name and status, by its engine's repository. A built-in is wrapped;
    it is certified once golden-tested and started by a playbook (CONTEXT.md)."""
    playbooks = "".join(p.read_text("utf-8") for p in (ROOT / "playbooks").glob("*.md"))
    parts: dict[str, tuple[str, str]] = {}
    for path in sorted((ROOT / "adapters").glob("*/adapter.yaml")):
        name = path.parent.name
        golden = (ROOT / "tests" / "golden" / name).is_dir()
        certified = golden and f"```json {name} " in playbooks
        source = yaml.safe_load(path.read_text("utf-8"))["engine"]["source"]
        parts[key(source)] = (name, "certified" if certified else "wrapped")
    return parts


def rows(
    tools: list[Tool], judged: list[dict[str, Any]], found: dict[str, Facts], today: datetime.date
) -> list[dict[str, Any]]:
    """One row per tool. A scored tool the list misses gets a row too."""
    by_key = {key(entry["url"]): entry for entry in judged}
    seeds = [Tool(e["name"], e["url"], e["category"]) for e in judged]
    merged: dict[str, Tool] = {}
    for tool in [*tools, *seeds]:
        merged.setdefault(key(tool.url), tool)
    parts = built_in()
    table: list[dict[str, Any]] = []
    for repo, tool in merged.items():
        entry = by_key.get(repo, {})
        seen = found.get(repo, Facts())
        if "licence" in entry:  # the script cannot name it; scores.yaml says why
            seen = replace(seen, licence=entry["licence"])
        adapter, status = parts.get(repo, ("", "listed"))
        table.append(
            {
                "name": tool.name,
                "url": entry.get("url", tool.url),
                "category": tool.category,
                "status": status,
                "adapter": adapter,
                "score": score(entry, seen, today),
                "licence": seen.licence,
                "last_commit": seen.last_commit,
                "authors_12_months": seen.authors,
            }
        )
    return sorted(table, key=lambda row: (-(row["score"] or 0), row["category"], row["name"]))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--latest", action="store_true", help="move to the list's newest commit")
    latest = parser.parse_args(argv).latest
    text, commit = read_list("HEAD" if latest else LIST_COMMIT.read_text("utf-8").strip())
    tools = listed(text)
    judged: list[dict[str, Any]] = yaml.safe_load(SCORES.read_text(encoding="utf-8"))
    today = datetime.datetime.now(datetime.UTC).date()
    urls = {key(url): url for url in [*(e["url"] for e in judged), *(t.url for t in tools)]}
    with ThreadPoolExecutor(max_workers=24) as pool:
        read = pool.map(facts, urls.values(), [today] * len(urls))
        found = dict(zip(urls, read, strict=True))
    table = rows(tools, judged, found, today)
    unread = sum(facts.authors is None for facts in found.values())
    with CATALOG.open(encoding="utf-8", newline="") as f:
        before = sum(1 for _ in csv.DictReader(f))
    if unread > MAX_LOSS * len(found) or len(table) < (1 - MAX_LOSS) * before:
        raise SystemExit(f"not written: {len(table)} tools (was {before}), {unread} not readable")
    with CATALOG.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, table[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    LIST_COMMIT.write_text(commit + "\n", encoding="utf-8", newline="\n")
    print(f"{len(table)} tools; {unread} repositories could not be read")
    print(f"Not wrapped yet, score {CANDIDATE} or more:")
    for row in table:
        if row["status"] == "listed" and (row["score"] or 0) >= CANDIDATE:
            print(f"  {row['score']} {row['name']}")


if __name__ == "__main__":
    main()
