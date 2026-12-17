"""Tests that docs/launch-checklist.md tracks every launch-gate item in docs/prd.html."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRD = ROOT / "docs" / "prd.html"
CHECKLIST = ROOT / "docs" / "launch-checklist.md"
GATE_SECTION_RE = re.compile(r'<section class="sec" id="gate">(.*?)</section>', re.DOTALL)
GATE_ITEM_RE = re.compile(r'<li><span class="ck"></span>(.*?)<span class="own', re.DOTALL)


def test_launch_checklist_covers_every_prd_gate_item_and_m6_steps() -> None:
    assert CHECKLIST.is_file(), "missing docs/launch-checklist.md"
    prd_html = PRD.read_text(encoding="utf-8")
    section = GATE_SECTION_RE.search(prd_html)
    assert section is not None, "could not find <section id='gate'> in docs/prd.html"
    prd_items = [
        re.sub(r"\s+", " ", item).strip() for item in GATE_ITEM_RE.findall(section.group(1))
    ]
    assert len(prd_items) == 8

    text = CHECKLIST.read_text(encoding="utf-8")
    assert "- [ ]" in text
    for item in prd_items:
        assert item in text, f"docs/launch-checklist.md missing PRD gate item: {item!r}"
    for required in (
        "PyPI",
        "Zenodo",
        "rulesets",
        "is:open label:dogfood label:critical",
        "uvx --from gta-2050 gta serve",
    ):
        assert required in text, f"docs/launch-checklist.md missing M6 launch step: {required!r}"
    assert "label:dogfood,critical" not in text
    assert "uvx gta-2050 serve" not in text
