"""Shared adapter CLI kit: argv, `--input`, `raw_result.json` and the `run-output` envelope.

Copied byte-for-byte into each Python adapter so every adapter stays self-contained (DEC-018).
"""

import argparse
import hashlib
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

RAW_RESULT = "raw_result.json"


@dataclass(frozen=True)
class Outcome:
    normalized: dict[str, Any]
    raw: Any
    warnings: list[str]
    engine_version: str | None = None
    assumptions: list[str] | None = None


def _default_error(exc: Exception) -> str:
    return (str(exc).strip() or type(exc).__name__)[:4000]


def cli(
    *,
    prog: str,
    run_types: Sequence[str],
    engine_version: str,
    assumptions: list[str],
    run: Callable[[dict[str, Any]], Outcome],
    prepare: Callable[[], None] | None = None,
    caught: tuple[type[Exception], ...] = (Exception,),
    format_error: Callable[[Exception], str] = _default_error,
) -> None:
    parser = argparse.ArgumentParser(prog=prog)
    commands = parser.add_subparsers(dest="command", required=True)
    sub = commands.add_parser("run")
    sub.add_argument("--run-type", required=True, choices=list(run_types))
    sub.add_argument("--input", required=True, type=Path)
    sub.add_argument("--out", required=True, type=Path)
    commands.add_parser("version")
    args = parser.parse_args()
    if args.command == "version":
        print(json.dumps({"engine_version": engine_version}))
        return
    output: dict[str, Any] = {
        "schema_version": "0.1",
        "engine_version": engine_version,
        "assumptions": assumptions,
        "warnings": [],
    }
    try:
        if prepare is not None:
            prepare()
        inputs = json.loads(args.input.read_text(encoding="utf-8"))
        outcome = run(inputs)
        data = json.dumps(outcome.raw, allow_nan=False).encode()
        (args.out / RAW_RESULT).write_bytes(data)
    except caught as exc:
        print(json.dumps(output | {"status": "failed", "error": {"message": format_error(exc)}}))
        return
    print(
        json.dumps(
            output
            | {
                "status": "succeeded",
                "engine_version": outcome.engine_version or engine_version,
                "assumptions": (
                    outcome.assumptions if outcome.assumptions is not None else assumptions
                ),
                "warnings": outcome.warnings,
                "normalized_result": outcome.normalized,
                "raw_result": {
                    "path": RAW_RESULT,
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "media_type": "application/json",
                },
            }
        )
    )
