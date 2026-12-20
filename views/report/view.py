"""The built-in report view: the body of the flagship report, one section per run.

It runs as a child process of the hub (ADR 0029): Evidence records as JSON on stdin, the page's
style and run sections as JSON on stdout. The hub draws the parts no view may change: the
answer, the mod stamp, the limitations note and the security policy (DEC-025). Every string
from a record is stripped of hidden characters and HTML-escaped (threat model T7 and T14).
"""

import html
import json
import re
import sys
import unicodedata
from collections.abc import Iterable, Sequence
from typing import Any

# The same hidden characters the hub strips (hub/evidence.py, T14).
HIDDEN_CATEGORIES = {"Cf", "Cc", "Zl", "Zp"}
SELECTORS = re.compile("[\u034f\ufe00-\ufe0f\U000e0100-\U000e01ef]")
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
    kept = SELECTORS.sub("", str(value))
    shown = "".join(
        c for c in kept if c in "\t\n" or unicodedata.category(c) not in HIDDEN_CATEGORIES
    )
    return html.escape(shown)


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


if __name__ == "__main__":
    records: list[dict[str, Any]] = json.loads(sys.stdin.read())
    json.dump({"style": STYLE, "sections": "".join(_run(r) for r in records)}, sys.stdout)
