"""An example report view mod: one card per run, its numbers large and its groups as bars.

gta runs it as `python -I view.py`: Evidence records as JSON on stdin, `{"style", "sections"}` as
JSON on stdout. Use the standard library only. The page frame allows no script and no remote load.
"""

import html
import json
import sys
from typing import Any, cast

STYLE = """
body{font:15px/1.5 system-ui,sans-serif;margin:0;padding:1rem;color:#16211e;background:#f7f8f6}
article{background:#fff;border:1px solid #d3dcd8;border-radius:8px;padding:1rem;margin:0 0 1rem}
h2{font-size:1.1rem;margin:0}p{margin:.25rem 0;color:#5b6964}
dl{display:flex;flex-wrap:wrap;gap:.5rem 2rem;margin:.75rem 0}dt{font-size:.8rem;color:#5b6964}
dd{margin:0;font-size:1.3rem;font-weight:600;overflow-wrap:anywhere}
.row{display:grid;grid-template-columns:12rem 1fr 6rem;gap:.5rem;align-items:center}
.row i{display:block;height:.7rem;background:#1e6b58;border-radius:3px}.row b{text-align:right}
@media(max-width:480px){.row{grid-template-columns:7rem 1fr 4rem}}
"""


def number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def shown(value: Any) -> str:
    if not number(value):
        return html.escape(str(value))
    if isinstance(value, float):
        value = round(value) if abs(value) >= 1000 else float(f"{value:.4g}")
    # Four digits stay plain, so a year reads as a year.
    return f"{value:,}" if abs(value) >= 10_000 else str(value)


def label(name: str) -> str:
    return html.escape(name.replace("_", " "))


def bars(name: str, group: dict[str, Any]) -> str:
    """Bars need one shared scale, so only a group of numbers that are all positive gets them."""
    values = {key: value for key, value in group.items() if number(value)}
    if len(values) < 2 or min(values.values()) < 0 or not max(values.values()):
        return ""
    top = max(values.values())
    rows = "".join(
        f'<div class="row"><span>{label(key)}</span>'
        f'<i style="width:{100 * value / top:.1f}%"></i><b>{shown(value)}</b></div>'
        for key, value in values.items()
    )
    return f"<h3>{label(name)}</h3>{rows}"


def card(record: dict[str, Any]) -> str:
    activity = record["activity"]
    result: dict[str, Any] = record["entity"].get("normalized_result", {})  # none if it failed
    facts = "".join(
        f"<div><dt>{label(name)}</dt><dd>{shown(value)}</dd></div>"
        for name, value in result.items()
        if number(value) or isinstance(value, str)
    )
    groups = "".join(
        bars(name, cast("dict[str, Any]", value))
        for name, value in result.items()
        if isinstance(value, dict)
    )
    engine = html.escape(f"{activity['engine']['name']} {activity['engine']['version']}")
    return (
        f"<article><h2>{label(activity['run_type'])}</h2>"
        f"<p>{engine} · {html.escape(activity['status'])}</p><dl>{facts}</dl>{groups}</article>"
    )


if __name__ == "__main__":
    records: list[dict[str, Any]] = json.loads(sys.stdin.read())
    json.dump({"style": STYLE, "sections": "".join(map(card, records))}, sys.stdout)
