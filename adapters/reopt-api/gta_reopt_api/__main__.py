"""`python -m gta_reopt_api run|version`, the adapter CLI contract in spec/README.md."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from gta_reopt_api import api, onsite_ppa

ENGINE = "API v3"
KEY = "NLR_DEVELOPER_API_KEY"
RAW_RESULT = "raw_result.json"
# Under the run type's 1,500 s timeout, so a slow job is a failed run, not a killed one.
DEADLINE_SECONDS = 1380


def _run(input_path: Path, out: Path) -> dict[str, Any]:
    output: dict[str, Any] = {
        "schema_version": "0.1",
        "engine_version": ENGINE,
        "assumptions": [],
        "warnings": [],
    }
    try:
        key = os.environ.get(KEY)
        if not key:
            raise ValueError(f"set {KEY} to your own NLR developer key (developer.nlr.gov/signup)")
        body = onsite_ppa.request(json.loads(input_path.read_text(encoding="utf-8")))
        response = onsite_ppa.scrub(api.solve(body, key, DEADLINE_SECONDS))
        result = onsite_ppa.result(response)
        data = json.dumps(response).encode()
        (out / RAW_RESULT).write_bytes(data)
    except (OSError, ValueError, api.ApiError) as exc:
        return output | {"status": "failed", "error": {"message": str(exc)[:4000]}}
    except (KeyError, TypeError) as exc:
        message = f"unexpected shape in the REopt response or an input file: {exc!r}"
        return output | {"status": "failed", "error": {"message": message[:4000]}}
    return output | {
        "status": "succeeded",
        "engine_version": result.engine_version,
        "normalized_result": result.normalized,
        "assumptions": result.assumptions,
        "warnings": result.warnings,
        "raw_result": {
            "path": RAW_RESULT,
            "sha256": hashlib.sha256(data).hexdigest(),
            "media_type": "application/json",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="gta_reopt_api")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--run-type", required=True, choices=["onsite_ppa"])
    run.add_argument("--input", required=True, type=Path)
    run.add_argument("--out", required=True, type=Path)
    commands.add_parser("version")
    args = parser.parse_args()
    if args.command == "version":
        print(json.dumps({"engine_version": ENGINE}))
    else:
        print(json.dumps(_run(args.input, args.out)))


main()
