"""The Evidence record and the redaction every adapter's text passes through (T4, T8, T14)."""

import base64
import functools
import importlib.metadata
import os
import re
import tomllib
import unicodedata
import urllib.parse
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from hub.loader import SPEC, Adapter

ERROR_LIMIT = 4000
# Characters that hide or reorder text (T14): format characters (bidi controls, zero-width
# characters, tag characters, the soft hyphen), controls other than tab and newline, line and
# paragraph separators; then the grapheme joiner and variation selectors, which are marks.
HIDDEN_CATEGORIES = {"Cf", "Cc", "Zl", "Zp"}
SELECTORS = re.compile("[\u034f\ufe00-\ufe0f\U000e0100-\U000e01ef]")
REDACTED = "[redacted]"
LIMITATIONS = (
    "These numbers are model estimates, not investment, financial or engineering advice. "
    "They depend on the engine and the inputs shown, and must be validated before any decision."
)


@functools.cache
def version() -> str:
    """The checkout's pyproject.toml, so an edit there counts at once; else the wheel's."""
    pyproject = SPEC.parent / "pyproject.toml"
    if not pyproject.is_file():
        return importlib.metadata.version("gta-2050")
    return tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"]


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _alternation(forms: Iterable[str], flags: int = 0) -> re.Pattern[str]:
    """One pattern for all the forms, longest first; with none, it never matches."""
    forms = sorted({f for f in forms if f}, key=len, reverse=True)
    return re.compile("|".join(map(re.escape, forms)) or r"(?!)", flags)


_HOME = _alternation({str(Path.home()), Path.home().as_posix()}, re.I if os.name == "nt" else 0)


def without_home(text: str) -> str:
    return _HOME.sub("~", text)


def visible(value: str) -> str:
    kept = SELECTORS.sub("", value)
    return "".join(
        c for c in kept if c in "\t\n" or unicodedata.category(c) not in HIDDEN_CATEGORIES
    )


class Redactor:
    """Removes declared secret values, plain, URL- and base64-encoded, from adapter text."""

    def __init__(self, secrets: Iterable[str]) -> None:
        forms: set[str] = set()
        for value in secrets:
            b64 = {base64.b64encode(value.encode()), base64.urlsafe_b64encode(value.encode())}
            forms |= {value, urllib.parse.quote(value, safe=""), urllib.parse.quote_plus(value)}
            forms |= {b.decode().rstrip("=") for b in b64}
        self._any = bool(forms - {""})
        # Percent-escapes may come back in either case.
        self._secrets = _alternation(forms, re.IGNORECASE)

    def error(self, text: str) -> str:
        """Secrets out, the home path as `~`. Redact before cutting, so no part of one is left."""
        return without_home(self._secrets.sub(REDACTED, text))

    def found_in(self, data: bytes) -> bool:
        return self._any and bool(self._secrets.search(data.decode("utf-8", "replace")))

    def in_key(self, value: Any) -> bool:
        """A secret in an object key, which redacting would rename or merge with another."""
        if isinstance(value, list):
            return any(self.in_key(item) for item in cast(list[Any], value))
        if isinstance(value, dict):
            items = cast(dict[str, Any], value).items()
            return any(self._secrets.search(k) or self.in_key(v) for k, v in items)
        return False

    def value(self, value: Any) -> Any:
        """Every string value inside a JSON value, redacted; `in_key` covers the keys."""
        if not self._any:
            return value
        if isinstance(value, str):
            return self._secrets.sub(REDACTED, value)
        if isinstance(value, list):
            return [self.value(item) for item in cast(list[Any], value)]
        if isinstance(value, dict):
            return {k: self.value(v) for k, v in cast(dict[str, Any], value).items()}
        return value


def record(
    adapter: Adapter,
    redact: Redactor,
    *,
    run_id: str,
    run_type: str,
    started_at: str,
    output: dict[str, Any] | None,
    error: str | None,
    used: list[dict[str, str]],
    lineage: list[str],
) -> dict[str, Any]:
    """The Evidence record, with the adapter's text redacted. An `error` makes it a failed run,
    whose `entity` stays empty; `output` is the adapter's run output, if it printed a valid one.

    Only adapter text is redacted: a short secret must never rewrite the hub's ids or hashes.
    """
    manifest = adapter.manifest
    text = ("normalized_result", "assumptions", "warnings", "engine_version")
    given: dict[str, Any] = output or {}
    out: dict[str, Any] = given | redact.value({k: given[k] for k in text if k in given})
    activity: dict[str, Any] = {
        "run_id": run_id,
        "run_type": run_type,
        "adapter": {
            "name": manifest["name"],
            "version": manifest["version"],
            "origin": adapter.origin,
            "content_hash": adapter.content_hash,
        },
        "engine": {
            "name": manifest["engine"]["name"],
            "version": out.get("engine_version", "unknown"),
        },
        "started_at": started_at,
        # Never before the start, even if the clock steps back during the run.
        "ended_at": max(now(), started_at),
        "status": "failed" if error else "succeeded",
    }
    if error:
        activity["error"] = redact.error(error)[:ERROR_LIMIT]
    keys = () if error else ("normalized_result", "raw_result")
    return {
        "schema_version": "0.1",
        "evidence_id": run_id,
        "entity": {key: out[key] for key in keys},
        "activity": activity,
        "agent": {"software": {"name": "gta-2050", "version": version()}},
        "used": used,
        "wasDerivedFrom": lineage,
        "assumptions": out.get("assumptions", []),
        "warnings": out.get("warnings", []),
        "methodology": manifest.get("methodology", []),
        "limitations_note": " ".join([LIMITATIONS, *manifest.get("limitations", [])]),
    }
