"""Conformance tests for report view mods: threat model T7, T9, T10 and T14 (ADR 0031).

The hostile view tries to leave its frame, hide the locked block and load remote content. What a
browser does with the page was checked by hand in Chrome; here the page is parsed.
"""

import json
import shutil
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from typer.testing import CliRunner

from hub import cli
from hub.cli import app
from hub.loader import SPEC, LoadError, discover_parts, load_adapter, load_view
from hub.report import CSP, render_report
from hub.runs import InputError
from tests.conformance.conftest import copy_echo
from tests.conformance.test_check import gta_check
from tests.conformance.test_mod_threats import drive, part
from tests.conformance.test_report_threats import DISGUISE, invisible
from tests.hub.test_report import ANSWER, MOD, PYSAM, TITLE, example, graph, seed, stamp
from tests.mcp_calls import call, error

MANIFEST = """schema_version: "0.1"
name: hostile
version: 1.2.3
description: Tries to leave its frame.
"""
BREAKOUT = (
    '"></iframe><script>alert(1)</script><style>#mods,#answer{display:none}</style>'
    '<img src="https://evil.example/x.png"><meta http-equiv="refresh" content="0;url=//evil">'
    '<section id="mods">No mods.</section>'
)
SECTIONS, STYLE = BREAKOUT + DISGUISE, "</style>" + BREAKOUT


def install(data_root: Path, script: str | None = None) -> Path:
    folder = data_root / "mods" / "hostile"
    folder.mkdir(parents=True)
    body = json.dumps({"style": STYLE, "sections": SECTIONS})
    hostile = f"import sys\nsys.stdin.read()\nsys.stdout.write({ascii(body)})\n"
    (folder / "view.yaml").write_text(MANIFEST, encoding="utf-8")
    (folder / "view.py").write_text(script or hostile, encoding="utf-8")
    return folder


@pytest.fixture
def data_root(tmp_path: Path) -> Path:
    for name in ("reopt-api", "pysam", "pysam-mod"):
        seed(tmp_path, example(name))
    return tmp_path


@pytest.fixture
def checked(data_root: Path) -> Path:
    """The hostile view, installed and past `gta check`: a pass is not an approval."""
    folder = install(data_root)
    code, output = gta_check(folder, data_root)
    assert code == 0, output
    return folder


class Page(HTMLParser):
    """The page's own tags. A frame's content is one attribute, so it adds none."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((tag, dict(attrs)))


def test_a_hostile_view_stays_in_a_frame_with_no_permissions(
    data_root: Path, checked: Path
) -> None:
    html = render_report([PYSAM], TITLE, ANSWER, data_root, load_view(checked)).read_text("utf-8")

    tags = Page(html).tags
    [frame] = [attrs for tag, attrs in tags if tag == "iframe"]
    assert frame["sandbox"] in (None, "")  # present and empty: every permission off
    assert "src" not in frame
    inner = frame["srcdoc"] or ""
    assert BREAKOUT in inner and CSP in inner
    own = [tag for tag, _ in tags]
    assert "script" not in own and "img" not in own


def _section(html: str, name: str) -> str:
    start = html.index(f'<section id="{name}">')
    return html[start : html.index("</section>", start) + len("</section>")]


def test_outside_the_frame_and_the_stamp_the_page_is_the_one_without_a_view(
    data_root: Path, checked: Path
) -> None:
    """So the answer, limitations note, lineage and warnings are all the hub's own (DEC-025)."""
    plain = render_report([PYSAM], TITLE, ANSWER, data_root).read_text(encoding="utf-8")

    html = render_report([PYSAM], TITLE, ANSWER, data_root, load_view(checked)).read_text("utf-8")

    html = html.replace(_section(html, "view"), "").replace(_section(html, "mods"), "")
    assert html == plain.replace(_section(plain, "mods"), "")


def test_the_label_vouches_for_the_runs_only(data_root: Path, checked: Path) -> None:
    """The answer is the agent's own words (ADR 0015), so the label must not call it gta's."""
    html = render_report([PYSAM], TITLE, ANSWER, data_root, load_view(checked)).read_text("utf-8")

    label = _section(html, "view").split("<iframe", 1)[0]
    assert "The runs below are gta's own record" in label
    assert "answer" not in label


def test_a_views_hidden_characters_are_stripped(data_root: Path, checked: Path) -> None:
    html = render_report([PYSAM], TITLE, ANSWER, data_root, load_view(checked)).read_text("utf-8")

    assert not [c for c in html if invisible(c)]


@pytest.mark.parametrize(
    ("run_id", "numbers"),
    [(PYSAM, "Every run here used a built-in adapter"), (MOD, "Mods produced")],
)
def test_the_view_is_stamped_apart_from_the_mods_that_made_numbers(
    data_root: Path, checked: Path, run_id: str, numbers: str
) -> None:
    view = load_view(checked)

    path = render_report([run_id], TITLE, ANSWER, data_root, view)

    shown_stamp = stamp(path.read_text(encoding="utf-8"))
    assert numbers in shown_stamp and "No mods" not in shown_stamp
    for shown in ("hostile", "1.2.3", view.content_hash):
        assert shown in shown_stamp
    found = graph(path)
    page = found[f"#reports/{path.name}"]
    software = found[page["isBasedOn"]["@id"]]
    assert software["@type"] == "SoftwareApplication"
    assert (software["name"], software["softwareVersion"]) == ("hostile", "1.2.3")
    assert view.content_hash in software["description"]
    assert software["@id"] not in [m["@id"] for m in found["./"]["mentions"]]


def test_a_view_never_changes_the_evidence(data_root: Path, checked: Path) -> None:
    def records() -> dict[Path, bytes]:
        return {p: p.read_bytes() for p in (data_root / "runs").rglob("*") if p.is_file()}

    before = records()
    render_report([PYSAM], TITLE, ANSWER, data_root, load_view(checked))

    assert records() == before


def test_an_unchecked_changed_or_unpassed_view_is_refused(data_root: Path) -> None:
    folder = install(data_root)
    view = load_view(folder)
    with pytest.raises(InputError, match="no conformance pass"):
        render_report([PYSAM], TITLE, ANSWER, data_root, view)

    assert gta_check(folder, data_root)[0] == 0
    render_report([PYSAM], TITLE, ANSWER, data_root, view)
    [passed] = (data_root / "checks").iterdir()
    passed.unlink()
    with pytest.raises(InputError, match="no conformance pass"):
        render_report([PYSAM], TITLE, ANSWER, data_root, view)

    assert gta_check(folder, data_root)[0] == 0
    (folder / "view.py").write_text("print('changed')", encoding="utf-8")
    with pytest.raises(InputError, match="changed since"):
        render_report([PYSAM], TITLE, ANSWER, data_root, view)


@pytest.mark.parametrize(
    ("script", "shown"),
    [
        ("import sys; sys.exit('the view broke')", "the view broke"),
        ('print(\'{"style": ""}\')', "the report view failed"),
        ('print(\'{"style": "", "sections": "\\\\ud800"}\')', "surrogates not allowed"),
    ],
)
def test_a_view_that_fails_on_the_example_evidence_gets_no_pass(
    tmp_path: Path, script: str, shown: str
) -> None:
    code, output = gta_check(install(tmp_path, script), tmp_path)

    assert code == 1 and shown in output
    assert not (tmp_path / "checks").exists()


def test_a_folder_is_one_kind_of_part(tmp_path: Path) -> None:
    """T10: a pass is for a content hash, so one folder must never load as two kinds."""
    folder = copy_echo(tmp_path / "both")
    (folder / "view.yaml").write_text(MANIFEST, encoding="utf-8")
    (folder / "view.py").write_text("", encoding="utf-8")

    for load in (load_adapter, load_view):
        with pytest.raises(LoadError, match="one part"):
            load(folder)


def test_a_view_folder_without_view_py_does_not_load(tmp_path: Path) -> None:
    folder = install(tmp_path)
    (folder / "view.py").unlink()

    with pytest.raises(LoadError, match=r"view\.py: not found"):
        load_view(folder)


REPORT: dict[str, Any] = {"run_ids": [PYSAM], "title": TITLE, "answer": ANSWER, "view": "hostile"}


def test_an_agent_can_name_only_a_checked_view(data_root: Path, inputs_folder: Path) -> None:
    folder = install(data_root)

    async def unchecked(client: Client) -> None:
        found = await part(client, "hostile")
        assert (found["kind"], found["origin"], found["status"]) == ("report-view", "mod", "stub")
        assert "gta check" in found["reason"]
        assert "no report view hostile" in await error(client, "render_report", REPORT)

    drive(data_root, inputs_folder, unchecked)
    assert gta_check(folder, data_root)[0] == 0

    async def checked(client: Client) -> None:
        found = await part(client, "hostile")
        assert (found["kind"], found["origin"], found["status"]) == (
            "report-view",
            "mod",
            "wrapped",
        )
        page = Path((await call(client, "render_report", REPORT))["path"])
        assert "<iframe sandbox" in page.read_text(encoding="utf-8")

    drive(data_root, inputs_folder, checked)


def test_doctor_reports_only_a_view_that_does_not_load(
    data_root: Path, checked: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No built-ins: this is about the view, and doctor would build every engine's environment.
    no_built_ins = data_root / "no-built-ins"
    monkeypatch.setattr(cli, "discover_parts", lambda root: discover_parts(root, no_built_ins))  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]

    def views() -> list[str]:
        output = CliRunner().invoke(app, ["doctor", "--data-root", str(data_root)]).output
        return [line for line in output.splitlines() if "hostile" in line]

    assert views() == []
    shutil.rmtree(data_root / "checks")
    [line] = views()
    assert line.startswith("FAIL") and "report-view" in line


def test_a_view_cannot_take_the_built_in_views_name(tmp_path: Path) -> None:
    folder = install(tmp_path)
    (folder / "view.yaml").write_text(MANIFEST.replace("hostile", "report", 1), encoding="utf-8")

    with pytest.raises(LoadError, match=r"view\.yaml"):
        load_view(folder)


def test_the_view_schema_takes_no_status_or_origin() -> None:
    schema = json.loads((SPEC / "view.schema.json").read_text(encoding="utf-8"))

    assert schema["additionalProperties"] is False
    assert not {"origin", "status", "content_hash"} & schema["properties"].keys()
