"""The static gallery of recorded reports (STRATEGY.md, Scope): copies, never redraws."""

import hashlib
import json
import re
import shutil
from html import escape
from pathlib import Path

import pytest

from scripts.report_gallery import EXAMPLES, GalleryError, build

REPORTS = sorted(EXAMPLES.glob("*/data/reports/*.html"))


def _copy_example(tmp_path: Path, name: str = "grid-hosting-capacity") -> tuple[Path, Path]:
    examples = tmp_path / "examples"
    shutil.copytree(EXAMPLES / name, examples / name)
    (page,) = (examples / name / "data" / "reports").glob("*.html")
    return examples, page


def _edit_crate(page: Path, title: str) -> None:
    path = page.with_suffix(".crate") / "ro-crate-metadata.json"
    crate = json.loads(path.read_text(encoding="utf-8"))
    for entity in crate["@graph"]:
        if entity["@id"] == "./":
            entity["name"] = title
        if entity["@id"] == f"#reports/{page.name}":
            entity["sha256"] = hashlib.sha256(page.read_bytes()).hexdigest()
    path.write_text(json.dumps(crate), encoding="utf-8")


def test_the_gallery_has_one_card_and_an_exact_copy_per_recorded_report(tmp_path: Path) -> None:
    index = build(EXAMPLES, tmp_path / "gallery")
    shown = index.read_text(encoding="utf-8")

    assert REPORTS
    assert shown.count("<article") == len(REPORTS)
    for page in REPORTS:
        name = page.parents[2].name
        copied = index.parent / name / page.name
        assert copied.read_bytes() == page.read_bytes()
        assert (copied.with_suffix(".crate") / "ro-crate-metadata.json").is_file()
        assert f'href="{name}/{page.name}"' in shown
        for record in (page.parents[1] / "runs").glob("*/evidence.json"):
            engine = json.loads(record.read_text(encoding="utf-8"))["activity"]["engine"]
            assert escape(f"{engine['name']} {engine['version']}") in shown


def test_the_index_runs_no_script_and_loads_nothing(tmp_path: Path) -> None:
    shown = build(EXAMPLES, tmp_path / "gallery").read_text(encoding="utf-8")

    assert "default-src 'none'" in shown
    assert not re.search(r"<script|<link|<img|<iframe|\ssrc=|url\(|@import", shown)


def test_the_answer_on_a_card_is_the_one_in_the_report(tmp_path: Path) -> None:
    shown = build(EXAMPLES, tmp_path / "gallery").read_text(encoding="utf-8")

    for page in REPORTS:
        answer = re.search(r'id="answer".*?<pre>(.*?)</pre>', page.read_text("utf-8"), re.DOTALL)
        assert answer and answer[1] in shown


def test_markup_in_a_title_or_an_answer_is_shown_as_text(tmp_path: Path) -> None:
    examples, page = _copy_example(tmp_path)
    marked = page.read_text(encoding="utf-8").replace(
        "24 nodes were tested", "&lt;script&gt;alert(1)&lt;/script&gt; 24 nodes were tested"
    )
    page.write_text(marked, encoding="utf-8", newline="\n")
    _edit_crate(page, "<img src=x onerror=alert(2)>")

    shown = build(examples, tmp_path / "gallery").read_text(encoding="utf-8")

    assert "&lt;script&gt;alert(1)" in shown and "&lt;img src=x" in shown
    assert "<script" not in shown and "<img" not in shown


def test_a_mod_run_carries_its_stamp_on_the_card(tmp_path: Path) -> None:
    examples, page = _copy_example(tmp_path)
    (record,) = (page.parents[1] / "runs").glob("*/evidence.json")
    evidence = json.loads(record.read_text(encoding="utf-8"))
    evidence["activity"]["adapter"]["origin"] = "mod"
    record.write_text(json.dumps(evidence), encoding="utf-8")
    crate = page.with_suffix(".crate") / "ro-crate-metadata.json"
    entry = f"runs/{record.parent.name}/evidence.json"
    graph = json.loads(crate.read_text(encoding="utf-8"))
    for entity in graph["@graph"]:
        if entity["@id"] == f"#{entry}":
            entity["sha256"] = hashlib.sha256(record.read_bytes()).hexdigest()
    crate.write_text(json.dumps(graph), encoding="utf-8")

    shown = build(examples, tmp_path / "gallery").read_text(encoding="utf-8")

    assert "not reviewed by gta" in shown
    assert evidence["activity"]["adapter"]["content_hash"] in shown


@pytest.mark.parametrize("changed", ["report", "evidence"])
def test_a_file_that_no_longer_matches_its_crate_is_refused(tmp_path: Path, changed: str) -> None:
    examples, page = _copy_example(tmp_path)
    (record,) = (page.parents[1] / "runs").glob("*/evidence.json")
    target = page if changed == "report" else record
    target.write_bytes(target.read_bytes() + b" ")

    with pytest.raises(GalleryError, match="sha256"):
        build(examples, tmp_path / "gallery")

    assert not (tmp_path / "gallery" / "index.html").exists()


def test_a_folder_gta_did_not_make_is_never_replaced(tmp_path: Path) -> None:
    out = tmp_path / "mine"
    out.mkdir()
    (out / "notes.txt").write_text("keep", encoding="utf-8")

    with pytest.raises(GalleryError, match="not a gallery"):
        build(EXAMPLES, out)

    assert (out / "notes.txt").read_text(encoding="utf-8") == "keep"


def test_a_build_that_stopped_halfway_can_be_run_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    examples, _ = _copy_example(tmp_path)

    def full_disk(*_: object) -> None:
        raise OSError("no space left")

    with monkeypatch.context() as patch:
        patch.setattr(shutil, "copyfile", full_disk)
        with pytest.raises(OSError, match="no space left"):
            build(examples, tmp_path / "gallery")

    assert build(examples, tmp_path / "gallery").is_file()
