"""Build a static gallery of the recorded reports in docs/examples/ (STRATEGY.md, Scope).

Usage: python -X utf8 scripts/report_gallery.py [--out FOLDER]
Copies each recorded report and its crate byte for byte and writes one index page over them.
Nothing is run or redrawn: titles, engines and mod stamps come from the crate and the Evidence,
the answer from the report itself. A file that no longer matches its crate stops the build.
"""

import argparse
import hashlib
import html
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hub.crate import METADATA, folder
from hub.evidence import LIMITATIONS
from hub.report import CSP, text

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "docs" / "examples"
ANSWER = re.compile(r'<section id="answer">.*?<pre>(.*?)</pre></section>', re.S)
MARKER = '<meta name="generator" content="gta report gallery">'
STYLE = """
:root{color-scheme:light dark;--ink:#1b1b1b;--soft:#5c5c5c;--line:#d9d9d9;--page:#fff;
--quiet:#f6f6f6;--accent:#b26b00}
@media(prefers-color-scheme:dark){:root{--ink:#ececec;--soft:#a9a9a9;--line:#3a3a3a;
--page:#161616;--quiet:#202020;--accent:#e0a04a}}
*{box-sizing:border-box}
body{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:0 auto;padding:1.5rem 1rem;
color:var(--ink);background:var(--page);overflow-wrap:anywhere}
h1{font-size:1.75rem;line-height:1.2;margin:0 0 .5rem}
h2{font-size:1.25rem;line-height:1.3;margin:0}
a{color:inherit;text-decoration-color:var(--accent);text-underline-offset:.2em}
a:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
article{border-top:1px solid var(--line);padding:1.5rem 0}
dl{display:grid;grid-template-columns:max-content 1fr;gap:.25rem 1rem;margin:.75rem 0}
dt{color:var(--soft)}dd{margin:0}
summary{cursor:pointer;padding:.5rem 0}
pre{font:inherit;white-space:pre-wrap;margin:0;border-left:4px solid var(--accent);
padding-left:1rem}
small,footer{color:var(--soft)}
.mods,.limits{background:var(--quiet);padding:.5rem 1rem}
"""


class GalleryError(Exception):
    """The gallery cannot be built honestly; the message says why."""


@dataclass(frozen=True)
class Recorded:
    example: str
    page: Path
    title: str
    recorded: str
    answer: str
    runs: list[dict[str, Any]]
    views: list[dict[str, Any]]


def _checked(path: Path, sha256: str) -> str:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise GalleryError(f"{path}: its sha256 is not the one its crate records")
    return data.decode("utf-8")


def _recorded(page: Path) -> Recorded:
    crate = json.loads((folder(page) / METADATA).read_text(encoding="utf-8"))
    entities: dict[str, dict[str, Any]] = {e["@id"]: e for e in crate["@graph"]}
    root = entities["./"]
    report = entities[root["mainEntity"]["@id"]]
    answer = ANSWER.search(_checked(page, report["sha256"]))
    if answer is None:
        raise GalleryError(f"{page}: no answer section")
    records = [entities[entities[run["@id"]]["subjectOf"]["@id"]] for run in root["mentions"]]
    data_root = page.parents[1]
    return Recorded(
        example=page.parents[2].name,
        page=page,
        title=root["name"],
        recorded=root["datePublished"][:10],
        answer=html.unescape(answer[1]),
        runs=[json.loads(_checked(data_root / r["localPath"], r["sha256"])) for r in records],
        views=[entities[report["isBasedOn"]["@id"]]] if "isBasedOn" in report else [],
    )


def _mods(report: Recorded) -> str:
    adapters = [run["activity"]["adapter"] for run in report.runs]
    stamps = [
        f"{a['name']} {a['version']}, content hash {a['content_hash']}"
        for a in adapters
        if a["origin"] == "mod"
    ] + [f"{v['name']} {v['softwareVersion']}. {v['description']}" for v in report.views]
    if not stamps:
        return ""
    items = "".join(f"<li>{text(stamp)}</li>" for stamp in dict.fromkeys(stamps))
    return f'<div class="mods"><p>Uses mods, not reviewed by gta:</p><ul>{items}</ul></div>'


def _card(report: Recorded) -> str:
    engines = dict.fromkeys(
        f"{e['name']} {e['version']}" for e in (run["activity"]["engine"] for run in report.runs)
    )
    shown = "<br>".join(text(engine) for engine in engines)
    link = f"{text(report.example)}/{text(report.page.name)}"
    return (
        f'<article><h2><a href="{link}">{text(report.title)}</a></h2>'
        f"<dl><dt>Playbook</dt><dd>{text(report.example)}</dd>"
        f"<dt>Engines</dt><dd>{shown}</dd>"
        f"<dt>Recorded</dt><dd>{text(report.recorded)}</dd></dl>{_mods(report)}"
        "<details><summary>Answer</summary><p><small>Written by whoever asked for the report. "
        "It is not a result of gta or of any engine.</small></p>"
        f"<pre>{text(report.answer)}</pre></details></article>"
    )


def _index(reports: list[Recorded]) -> str:
    return (
        f'<!doctype html><html lang="en"><head><meta charset="utf-8">{MARKER}'
        f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>gta: recorded reports</title><style>{STYLE}</style></head><body>"
        "<header><h1>Recorded reports</h1><p>Each report is a copy of a real recorded run, on "
        "synthetic or generic inputs.</p></header>"
        f"<main>{''.join(_card(report) for report in reports)}</main>"
        f'<footer><p class="limits">{text(LIMITATIONS)}</p></footer></body></html>\n'
    )


def build(examples: Path, out: Path) -> Path:
    """Write the gallery to `out`, replacing only an earlier gallery, and return its index."""
    reports = [_recorded(page) for page in sorted(examples.glob("*/data/reports/*.html"))]
    if not reports:
        raise GalleryError(f"{examples}: no recorded reports")
    index = out / "index.html"
    if out.exists() and any(out.iterdir()):
        if not index.is_file() or MARKER not in index.read_text(encoding="utf-8"):
            raise GalleryError(f"{out}: not a gallery this script made, so it is left alone")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    # Marked first, so a build that stops halfway can be run again.
    index.write_text(MARKER, encoding="utf-8")
    for report in reports:
        target = out / report.example / report.page.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(report.page, target)
        shutil.copytree(folder(report.page), folder(target))
    index.write_text(_index(reports), encoding="utf-8", newline="\n")
    return index


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the gallery of recorded reports.")
    parser.add_argument("--out", type=Path, default=ROOT / ".tmp" / "gallery")
    try:
        print(build(EXAMPLES, parser.parse_args().out))
    except (GalleryError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
