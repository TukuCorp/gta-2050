"""Conformance tests for the offline report: threat model T7 and T14 (docs/security).

The echo fixture adapter returns hostile text as engine output, and the agent's `title` and
`answer` carry the same text (ADR 0015).
"""

import unicodedata
from html.parser import HTMLParser
from pathlib import Path

import pytest

from hub.loader import Adapter
from hub.report import ANSWER_LIMIT, TITLE_LIMIT, render_report
from hub.runs import InputError
from tests.conformance.echo_runs import result, run_echo

MARKUP = '<script>alert(1)</script><img src="https://evil.example/x.png" onerror="alert(2)">'
# Each hides or reorders text: right-to-left override, zero-width space and joiner, isolates, BOM,
# Arabic letter mark, soft hyphen, Mongolian vowel separator, grapheme joiner, a variation selector,
# line and paragraph separators, and tag characters spelling "hi" (invisible prompt text).
DISGUISE = (
    "pay \u202eelbaliava\u202c now\u200b\u200d\u2066x\u2069\ufeff\u061c"
    "\u00ad\u180e\u034f\ufe0f\u2028\u2029\U000e0068\U000e0069\U000e0100"
)
# Every tag the report itself may use; anything else came from untrusted text.
TAGS = {
    "html", "head", "meta", "title", "style", "body", "header", "main", "section", "h1", "h2",
    "h3", "p", "table", "thead", "tbody", "tr", "th", "td", "ul", "li", "code", "pre", "footer",
    "small", "strong",
}  # fmt: skip


def invisible(char: str) -> bool:
    """Format and separator characters, the grapheme joiner and variation selectors."""
    selector = 0xFE00 <= ord(char) <= 0xFE0F or 0xE0100 <= ord(char) <= 0xE01EF
    return unicodedata.category(char) in ("Cf", "Zl", "Zp") or char == "͏" or selector


class Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: list[tuple[str, list[tuple[str, str | None]]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.found.append((tag, attrs))


def tags(html: str) -> list[tuple[str, list[tuple[str, str | None]]]]:
    parser = Tags()
    parser.feed(html)
    return parser.found


def echo_report(
    echo: Adapter, data_root: Path, inputs_folder: Path, text: str, title: str, answer: str
) -> str:
    run = run_echo(echo, data_root, inputs_folder, {"text": text})
    assert result(run)["inputs"]["text"] == text
    return render_report([run.folder.name], title, answer, data_root).read_text(encoding="utf-8")


def test_report_escapes_engine_text(echo: Adapter, data_root: Path, inputs_folder: Path) -> None:
    html = echo_report(echo, data_root, inputs_folder, MARKUP, MARKUP[:200], MARKUP)

    found = tags(html)
    assert {tag for tag, _ in found} <= TAGS
    for tag, attrs in found:
        names = {name for name, _ in attrs}
        assert not names & {"src", "href", "srcset", "action", "background"}, tag
        assert not any(name.startswith("on") for name in names), tag
    assert "&lt;script&gt;" in html
    # Defence in depth: the page forbids scripts and every remote load.
    assert "default-src 'none'" in html


def test_report_marks_the_answer_as_the_agents_words(
    echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    html = echo_report(echo, data_root, inputs_folder, "x", "A question", "A conclusion")

    answer = html.split('<section id="answer">', 1)[1].split("</section>", 1)[0]
    assert "A conclusion" in answer
    assert "Written by the AI agent" in answer


def test_report_strips_bidi(echo: Adapter, data_root: Path, inputs_folder: Path) -> None:
    html = echo_report(echo, data_root, inputs_folder, DISGUISE, DISGUISE, DISGUISE)

    assert not [c for c in html if invisible(c)]
    assert html.count("pay elbaliava nowx") == 3


@pytest.mark.parametrize(
    ("title", "answer"),
    [
        ("", "fine"),
        ("fine", ""),
        ("   \n", "fine"),
        ("fine", "\u200b\u200b"),
        ("x" * (TITLE_LIMIT + 1), "fine"),
        ("fine", "x" * (ANSWER_LIMIT + 1)),
        # Counted in code points as sent, before the hidden characters are stripped.
        ("\u200b" + "x" * TITLE_LIMIT, "fine"),
    ],
)
def test_report_bounds_title_and_answer(tmp_path: Path, title: str, answer: str) -> None:
    """The text is checked before any run is read, so no run is needed."""
    with pytest.raises(InputError, match="title|answer"):
        render_report([f"run_{'b' * 32}"], title, answer, tmp_path)
    assert not (tmp_path / "reports").exists()


def test_report_takes_title_and_answer_at_their_limits(
    echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    run = run_echo(echo, data_root, inputs_folder, {})
    title, answer = "\U0001f600" * TITLE_LIMIT, "y" * ANSWER_LIMIT

    html = render_report([run.folder.name], title, answer, data_root).read_text(encoding="utf-8")

    assert title in html and answer in html
