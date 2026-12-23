"""`python -m gta_pandapower_n1 run|version`, the adapter CLI contract in spec/README.md."""

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from gta_pandapower_n1 import security

RAW_RESULT = "raw_result.json"


def _run(input_path: Path, out: Path) -> dict[str, Any]:
    output: dict[str, Any] = {
        "schema_version": "0.1",
        "engine_version": security.VERSION,
        "assumptions": security.ASSUMPTIONS,
        "warnings": [],
    }
    try:
        inputs = json.loads(input_path.read_text(encoding="utf-8"))
        result, raw, warnings = security.run(inputs)
        data = json.dumps(raw, allow_nan=False).encode()
        (out / RAW_RESULT).write_bytes(data)
    except Exception as exc:  # pandapower raises its own and plain errors alike
        message = (str(exc).strip() or type(exc).__name__)[:4000]
        return output | {"status": "failed", "error": {"message": message}}
    return output | {
        "status": "succeeded",
        "warnings": warnings,
        "normalized_result": result,
        "raw_result": {
            "path": RAW_RESULT,
            "sha256": hashlib.sha256(data).hexdigest(),
            "media_type": "application/json",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="gta_pandapower_n1")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--run-type", required=True, choices=["n1_security"])
    run.add_argument("--input", required=True, type=Path)
    run.add_argument("--out", required=True, type=Path)
    commands.add_parser("version")
    args = parser.parse_args()
    if args.command == "version":
        print(json.dumps({"engine_version": security.VERSION}))
    else:
        print(json.dumps(_run(args.input, args.out)))


main()
