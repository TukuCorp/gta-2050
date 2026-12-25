"""Tests that README.md stays aligned with built-in adapters, playbooks, and CLI commands."""

import json
import re
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
JSON_BLOCK_RE = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)
PLAYBOOK_JSON_RE = re.compile(r"```json [^\n]+\n(.*?)\n```", re.DOTALL)
GOLDEN_PATH_RE = re.compile(r"tests/golden/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


def test_readme_names_every_builtin_adapter_and_playbook() -> None:
    text = README.read_text(encoding="utf-8")
    adapters = sorted(p.parent.name for p in (ROOT / "adapters").glob("*/adapter.yaml"))
    playbooks = sorted(p.stem for p in (ROOT / "playbooks").glob("*.md"))

    assert adapters and playbooks
    for name in adapters:
        assert name in text, f"README.md does not mention adapter {name!r}"
    for name in playbooks:
        assert name in text, f"README.md does not mention playbook {name!r}"
    assert "The hub runs PySAM and the REopt API; the other engines arrive" not in text


def test_readme_documents_cli_commands_and_citation() -> None:
    text = README.read_text(encoding="utf-8")

    for token in ("gta doctor", "gta serve", "gta check", "gta --skill", "CITATION.cff"):
        assert token in text, f"README.md missing {token!r}"


def test_readme_has_valid_mcp_client_config_json() -> None:
    text = README.read_text(encoding="utf-8")
    blocks = JSON_BLOCK_RE.findall(text)
    assert blocks, "README.md has no ```json block for MCP client configuration"

    found_serve = False
    for block in blocks:
        parsed: Any = json.loads(block)
        if isinstance(parsed, dict) and "mcpServers" in parsed:
            servers = cast(dict[str, Any], parsed["mcpServers"])
            for cfg in servers.values():
                if isinstance(cfg, dict):
                    args = cast(dict[str, Any], cfg).get("args", [])
                    if isinstance(args, list) and "serve" in args:
                        found_serve = True
    assert found_serve, "README.md JSON block must configure an MCP server running `serve`"


def test_readme_lists_exact_flat_playbook_input_files() -> None:
    text = README.read_text(encoding="utf-8")
    assert "from `tests/golden/` into your `--inputs` folder" not in text

    playbook_csvs: set[str] = set()
    for playbook in sorted((ROOT / "playbooks").glob("*.md")):
        for block in PLAYBOOK_JSON_RE.findall(playbook.read_text(encoding="utf-8")):
            parsed: Any = json.loads(block)
            if isinstance(parsed, dict):
                for val in cast(dict[str, Any], parsed).values():
                    if isinstance(val, str) and val.endswith(".csv"):
                        playbook_csvs.add(val)

    assert playbook_csvs, "expected CSV inputs in playbook JSON examples"
    golden_dirs = [
        ROOT / "tests" / "golden" / "reopt-api",
        ROOT / "tests" / "golden" / "pacta",
        ROOT / "tests" / "golden" / "pandapower-n1",
    ]
    for name in sorted(playbook_csvs):
        assert name in text, f"README.md missing playbook input CSV {name!r}"
        assert any((folder / name).is_file() for folder in golden_dirs), (
            f"playbook CSV {name!r} not found in golden folders"
        )

    for rel_path in GOLDEN_PATH_RE.findall(text):
        assert (ROOT / rel_path).exists(), f"README.md references missing path {rel_path!r}"
