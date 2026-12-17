"""Fail if any given file contains a name from the private denylist (CON-001).

Reports only file:line and hides matching paths, so the names never reach a log,
CI output or a worker model.
"""

import codecs
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

EXIT_MATCH = 1
EXIT_NO_DENYLIST = 2
UTF16_BOMS = (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)


def denylist_path() -> Path:
    configured = os.environ.get("GTA_DENYLIST")
    if configured:
        return Path(configured)
    common_dir = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return Path(common_dir).parent.parent / "gta-work" / "denylist.txt"


def normalized(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def term_regex(line: str) -> str:
    return r"[\s_-]+".join(re.escape(word) for word in line.split())


def compile_terms(path: Path) -> re.Pattern[str] | None:
    lines = (line.strip() for line in normalized(path.read_text(encoding="utf-8-sig")).splitlines())
    terms = [term_regex(line) for line in lines if line and not line.startswith("#")]
    if not terms:
        return None
    return re.compile(rf"(?<![^\W_])(?:{'|'.join(terms)})(?![^\W_])", re.IGNORECASE)


def decoded(raw: bytes) -> str:
    if raw[:2] in UTF16_BOMS:
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def matching_lines(path: Path, pattern: re.Pattern[str]) -> list[int]:
    text = normalized(decoded(path.read_bytes()))
    return sorted({text.count("\n", 0, match.start()) + 1 for match in pattern.finditer(text)})


def findings(name: str, pattern: re.Pattern[str]) -> list[str]:
    path = Path(name)
    path_matches = pattern.search(normalized(name)) is not None
    label = "<hidden path>" if path_matches else name
    path_finding = [f"{label}: file path matches a denylisted name"] if path_matches else []
    lines = matching_lines(path, pattern) if path.is_file() and not path.is_symlink() else []
    return path_finding + [f"{label}:{line}: matches a denylisted name" for line in lines]


def main(files: list[str]) -> int:
    source = denylist_path()
    if not source.is_file():
        print(
            f"denylist not found at {source}; set GTA_DENYLIST or create gta-work", file=sys.stderr
        )
        return EXIT_NO_DENYLIST
    pattern = compile_terms(source)
    if pattern is None:
        print(f"warning: {source} has no names, so nothing was scanned", file=sys.stderr)
        return 0
    found = [finding for name in files for finding in findings(name, pattern)]
    for finding in found:
        print(finding)
    return EXIT_MATCH if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
