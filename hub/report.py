"""The offline HTML report: one self-contained page from runs and their lineage.

Every string in it that the hub did not write, engine text and the agent's `title` and `answer`
alike, is stripped of hidden characters and HTML-escaped (threat model T7 and T14, ADR 0015).
The mod stamp is computed here from the lineage, never stored (ADR 0009).
"""

import hashlib
import html
import json
import secrets
import subprocess
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any, cast

from hub import crate, evidence, runs
from hub.evidence import visible
from hub.loader import VIEWS, View, refusal, write_whole
from hub.runner import RunError, basic_env, launch
from hub.runs import InputError

TITLE_LIMIT = 200
VIEW = VIEWS / "report" / "view.py"
VIEW_TIMEOUT = 60
VIEW_KEYS = ("style", "sections")
ANSWER_LIMIT = 4000
# Blocks scripts and every remote load, should anything ever get past the escaping (T7).
CSP = "default-src 'none'; style-src 'unsafe-inline'"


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


def _stamp(records: list[dict[str, Any]], view: View | None) -> str:
    if view is None:
        return _run_stamp(records, "No mods: every")
    drawn = (view.manifest["name"], view.manifest["version"], view.content_hash)
    note = "<p>A mod drew the framed view below. It made no numbers and is not reviewed by gta.</p>"
    head = ("Mod report view", "Version", "Content hash")
    return _run_stamp(records, "Every") + note + _table(head, [drawn])


def _run_stamp(records: list[dict[str, Any]], every: str) -> str:
    mods = [r["activity"] for r in records if r["activity"]["adapter"]["origin"] == "mod"]
    if not mods:
        return f"<p>{every} run here used a built-in adapter.</p>"
    rows = [
        (a["adapter"]["name"], a["adapter"]["version"], a["adapter"]["content_hash"], a["run_id"])
        for a in mods
    ]
    note = (
        "<p><strong>Mods produced some of these numbers.</strong> A mod is not reviewed by gta.</p>"
    )
    return note + _table(("Mod adapter", "Version", "Content hash", "Run"), rows)


def draw(script: Path, records: list[dict[str, Any]]) -> dict[str, str]:
    """A view's style and sections, from its own `python -I` (ADR 0029). The hub trusts only the
    built-in view's HTML as its own; a mod's goes into a frame."""
    argv = [sys.executable, "-I", "-X", "utf8", str(script)]
    try:
        done = launch(argv, basic_env(), script.parent, VIEW_TIMEOUT, json.dumps(records))
        body: Any = json.loads(done.stdout) if done.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
        raise RunError(f"the report view failed: {evidence.without_home(str(exc))}") from exc
    if not isinstance(body, dict) or not all(
        isinstance(cast(dict[str, Any], body).get(key), str) for key in VIEW_KEYS
    ):
        raise RunError(f"the report view failed: {evidence.without_home(done.stderr[-500:])}")
    return {key: cast(dict[str, str], body)[key] for key in VIEW_KEYS}


def _frame(view: View, records: list[dict[str, Any]]) -> str:
    """A mod view's page in a frame with every permission off: no script, form, link or remote
    load works, and its style and markup cannot reach the hub's own page (ADR 0031)."""
    body = draw(view.folder / "view.py", records)
    inner = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'
        f"<style>{body['style']}</style></head><body>{body['sections']}</body></html>"
    )
    return (
        '<section id="view"><h2>Report view</h2>'
        f"<p><small>Drawn by the mod {text(view.manifest['name'])}, not by gta. The answer above "
        "and the runs below are gta's own record.</small></p>"
        '<iframe sandbox title="Report view drawn by a mod" '
        'style="box-sizing:border-box;width:100%;height:80vh;border:1px solid #ccc" '
        f'srcdoc="{text(inner)}"></iframe></section>'
    )


def page(records: list[dict[str, Any]], title: str, answer: str, view: View | None) -> str:
    body = draw(VIEW, records)
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{text(title)}</title><style>{body['style']}</style></head><body>"
        f"<header><h1>{text(title)}</h1></header><main>"
        '<section id="answer"><h2>Answer</h2>'
        "<p><small>Written by the AI agent that asked for this report. It is not a result of "
        "gta or of any engine; check it against the runs below.</small></p>"
        f"<pre>{text(answer)}</pre></section>"
        f'<section id="mods"><h2>Mods</h2>{_stamp(records, view)}</section>'
        f'<p class="limits">{text(evidence.LIMITATIONS)}</p>'
        f"{_frame(view, records) if view else ''}{body['sections']}</main>"
        f"<footer><small>Built offline by gta-2050 {text(evidence.version())} from the "
        "Evidence records named above.</small></footer></body></html>\n"
    )


def render_report(
    run_ids: Sequence[str], title: str, answer: str, data_root: Path, view: View | None = None
) -> Path:
    """Write the report and return its path, which the hub alone chooses (ADR 0015).

    Raises InputError for bad text, a run without a valid record or a view the hub must not run;
    no file is written then.
    """
    _check("title", title, TITLE_LIMIT)
    _check("answer", answer, ANSWER_LIMIT)
    if not run_ids:
        raise InputError("a report needs at least one run")
    if view and (refused := refusal(view, data_root)) is not None:
        raise InputError(f"the report view {view.manifest['name']}: {refused}")
    records = lineage(run_ids, data_root)
    content = page(records, title, answer, view)
    path = data_root / "reports" / f"report_{secrets.token_hex(16)}.html"
    sha256 = hashlib.sha256(content.encode()).hexdigest()
    metadata = crate.metadata(records, title, path.name, sha256, data_root, view)
    # The crate first and the page last: a page always has its crate (a failed page write can
    # leave a crate alone, which names a page that does not exist).
    write_whole(crate.folder(path) / crate.METADATA, metadata)
    write_whole(path, content)
    return path
