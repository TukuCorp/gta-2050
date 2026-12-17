"""The offline HTML report: one self-contained page from runs and their lineage.

Every string in it that the hub did not write, engine text and the agent's `title` and `answer`
alike, is stripped of hidden characters and HTML-escaped (threat model T7 and T14, ADR 0015).
The mod stamp is computed here from the lineage, never stored (ADR 0009).
"""

import hashlib
import html
import json
import secrets
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from hub import crate, evidence, runs
from hub.evidence import visible
from hub.loader import write_whole
from hub.runs import InputError

TITLE_LIMIT = 200
ANSWER_LIMIT = 4000
# Blocks scripts and every remote load, should anything ever get past the escaping (T7).
CSP = "default-src 'none'; style-src 'unsafe-inline'"
STYLE = """
body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:0 auto;padding:1rem;color:#1b1b1b}
h1{font-size:1.5rem}h2{margin-top:2rem;border-bottom:1px solid #ccc}
table{border-collapse:collapse;width:100%;margin:.5rem 0;table-layout:fixed}
th,td{border:1px solid #ddd;padding:.25rem .5rem;text-align:left;vertical-align:top}
th,td,code,pre,p{overflow-wrap:anywhere}pre{white-space:pre-wrap;margin:0}
#answer{border-left:4px solid #b26b00;padding-left:1rem}
#mods,.limits{background:#f6f6f6;padding:.5rem 1rem}
"""


def text(value: Any) -> str:
    """Untrusted text, safe to place in the page: hidden characters out, then escaped."""
    return html.escape(visible(str(value)))


def _check(field: str, value: str, limit: int) -> None:
    """Counted in code points as sent, before stripping (ADR 0015)."""
    if len(value) > limit:
        raise InputError(f"{field} is longer than {limit} characters")
    if not visible(value).strip():
        raise InputError(f"{field} is empty")


def lineage(run_ids: Sequence[str], data_root: Path) -> list[dict[str, Any]]:
    """The requested runs' records, then every run they derive from, each once."""
    records: dict[str, dict[str, Any]] = {}
    queue = list(run_ids)
    while queue:
        run_id = queue.pop(0)
        if run_id not in records:
            records[run_id] = runs.record(run_id, data_root)
            queue += records[run_id]["wasDerivedFrom"]
    return list(records.values())


def _cell(value: Any) -> str:
    shown = value if isinstance(value, str) else json.dumps(value, indent=1)
    return f"<pre>{text(shown)}</pre>" if "\n" in shown else text(shown)


def _table(head: Sequence[str], rows: Iterable[Iterable[Any]]) -> str:
    cells = "".join(f"<th>{text(h)}</th>" for h in head)
    header = f"<thead><tr>{cells}</tr></thead>" if any(head) else ""
    body = "".join("<tr>" + "".join(f"<td>{_cell(c)}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table>{header}<tbody>{body}</tbody></table>"


def _list(items: Iterable[Any]) -> str:
    shown = "".join(f"<li>{text(item)}</li>" for item in items)
    return f"<ul>{shown}</ul>" if shown else "<p>None.</p>"


def _stamp(records: list[dict[str, Any]]) -> str:
    mods = [r["activity"] for r in records if r["activity"]["adapter"]["origin"] == "mod"]
    if not mods:
        return "<p>No mods: every run here used a built-in adapter.</p>"
    rows = [
        (a["adapter"]["name"], a["adapter"]["version"], a["adapter"]["content_hash"], a["run_id"])
        for a in mods
    ]
    note = (
        "<p><strong>Mods produced some of these numbers.</strong> A mod is not reviewed by gta.</p>"
    )
    return note + _table(("Mod adapter", "Version", "Content hash", "Run"), rows)


def _run(record: dict[str, Any]) -> str:
    activity = record["activity"]
    adapter, engine = activity["adapter"], activity["engine"]
    facts = [
        ("Status", activity["status"]),
        ("Run type", activity["run_type"]),
        ("Adapter", f"{adapter['name']} {adapter['version']} ({adapter['origin']})"),
        ("Adapter content hash", adapter["content_hash"]),
        ("Engine", f"{engine['name']} {engine['version']}"),
        ("Started", activity["started_at"]),
        ("Ended", activity["ended_at"]),
        ("Derived from", ", ".join(record["wasDerivedFrom"]) or "nothing"),
    ]
    if "error" in activity:
        facts.append(("Error", activity["error"]))
    parts = [f"<h2>Run <code>{text(activity['run_id'])}</code></h2>", _table((), facts)]
    entity = record["entity"]
    if "normalized_result" in entity:
        parts += [
            "<h3>Result</h3>",
            _table(("Field", "Value"), entity["normalized_result"].items()),
        ]
        raw = entity["raw_result"]
        parts.append(
            f"<p>Raw result: <code>{text(raw['path'])}</code>, sha256 {text(raw['sha256'])}</p>"
        )
    used = [(u["role"], u["path"], u["sha256"], u.get("licence", "")) for u in record["used"]]
    parts += ["<h3>Inputs used</h3>", _table(("Role", "Path", "sha256", "Licence"), used)]
    parts += ["<h3>Assumptions</h3>", _list(record["assumptions"])]
    parts += ["<h3>Warnings</h3>", _list(record["warnings"])]
    methods = [
        f"{m['name']} ({m['url']})" if "url" in m else m["name"] for m in record["methodology"]
    ]
    parts += ["<h3>Methodology</h3>", _list(methods)]
    parts.append(f'<p class="limits">{text(record["limitations_note"])}</p>')
    return f"<section>{''.join(parts)}</section>"


def page(records: list[dict[str, Any]], title: str, answer: str) -> str:
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{text(title)}</title><style>{STYLE}</style></head><body>"
        f"<header><h1>{text(title)}</h1></header><main>"
        '<section id="answer"><h2>Answer</h2>'
        "<p><small>Written by the AI agent that asked for this report. It is not a result of "
        "gta or of any engine; check it against the runs below.</small></p>"
        f"<pre>{text(answer)}</pre></section>"
        f'<section id="mods"><h2>Mods</h2>{_stamp(records)}</section>'
        f'<p class="limits">{text(evidence.LIMITATIONS)}</p>'
        f"{''.join(_run(r) for r in records)}</main>"
        f"<footer><small>Built offline by gta-2050 {text(evidence.version())} from the "
        "Evidence records named above.</small></footer></body></html>\n"
    )


def render_report(run_ids: Sequence[str], title: str, answer: str, data_root: Path) -> Path:
    """Write the report and return its path, which the hub alone chooses (ADR 0015).

    Raises InputError for bad text or a run without a valid record; no file is written then.
    """
    _check("title", title, TITLE_LIMIT)
    _check("answer", answer, ANSWER_LIMIT)
    if not run_ids:
        raise InputError("a report needs at least one run")
    records = lineage(run_ids, data_root)
    content = page(records, title, answer)
    path = data_root / "reports" / f"report_{secrets.token_hex(16)}.html"
    sha256 = hashlib.sha256(content.encode()).hexdigest()
    metadata = crate.metadata(records, title, path.name, sha256, data_root)
    # The crate first and the page last: a page always has its crate (a failed page write can
    # leave a crate alone, which names a page that does not exist).
    write_whole(crate.folder(path) / crate.METADATA, metadata)
    write_whole(path, content)
    return path
