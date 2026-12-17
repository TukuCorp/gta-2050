"""`python -m gta_pysam run|version`, the adapter CLI contract in spec/README.md."""

import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, cast

from gta_pysam import single_owner

HOURS = 8760
RAW_RESULT = "raw_result.json"
INDEX = re.compile(r"0|[1-9][0-9]*")


def _pointed(path: str, pointer: str) -> list[float]:
    try:
        value: Any = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"generation_profile is not a JSON file: {exc}") from None
    for token in pointer.split("/")[1:]:
        key = token.replace("~1", "/").replace("~0", "~")
        try:
            # RFC 6901 array indexes are plain decimals with no leading zero.
            step: int | str = int(key) if isinstance(value, list) and INDEX.fullmatch(key) else key
            value = cast(Any, value)[step]
        except (KeyError, IndexError, TypeError):
            raise ValueError(f"generation_pointer {pointer} names nothing in the file") from None
    if not isinstance(value, list) or not all(
        isinstance(v, int | float) and not isinstance(v, bool) for v in cast(list[Any], value)
    ):
        raise ValueError(f"generation_pointer {pointer} must name an array of numbers")
    return [float(v) for v in cast(list[float], value)]


def _generation(inputs: dict[str, Any]) -> list[float]:
    if ("generation_kw" in inputs) == ("generation_profile" in inputs):
        raise ValueError("give exactly one of generation_kw and generation_profile")
    if "generation_kw" in inputs:
        series = [float(kw) for kw in inputs["generation_kw"]]
    elif "generation_pointer" in inputs:
        series = _pointed(inputs["generation_profile"], inputs["generation_pointer"])
    else:
        with open(inputs["generation_profile"], encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != ["generation_kw"]:
                raise ValueError("generation_profile needs one column named generation_kw")
            series = [float(row["generation_kw"]) for row in reader]
    if len(series) != HOURS:
        raise ValueError(f"generation needs {HOURS} hourly values, got {len(series)}")
    if not all(math.isfinite(kw) and kw >= 0 for kw in series):
        raise ValueError("generation values must be finite and not negative")
    if inputs["generation_per_kw"]:
        return [kw * inputs["system_capacity_kw"] for kw in series]
    return series


def _finite(value: Any) -> Any:
    """JSON has no NaN or infinity; the engine reports undefined values that way."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, list | tuple):
        return [_finite(v) for v in value]  # pyright: ignore[reportUnknownVariableType]
    if isinstance(value, dict):
        return {k: _finite(v) for k, v in value.items()}  # pyright: ignore[reportUnknownVariableType]
    return value


def _run(input_path: Path, out: Path) -> dict[str, Any]:
    output: dict[str, Any] = {
        "schema_version": "0.1",
        "engine_version": single_owner.VERSION,
        "assumptions": single_owner.ASSUMPTIONS,
        "warnings": [],
    }
    try:
        inputs = json.loads(input_path.read_text(encoding="utf-8"))
        result, raw, warnings = single_owner.run(inputs, _generation(inputs))
        data = json.dumps(_finite(raw), allow_nan=False).encode()
        (out / RAW_RESULT).write_bytes(data)
    except Exception as exc:  # PySAM raises a bare Exception for every engine error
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
    parser = argparse.ArgumentParser(prog="gta_pysam")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--run-type", required=True, choices=["ppa_single_owner"])
    run.add_argument("--input", required=True, type=Path)
    run.add_argument("--out", required=True, type=Path)
    commands.add_parser("version")
    args = parser.parse_args()
    if args.command == "version":
        print(json.dumps({"engine_version": single_owner.VERSION}))
    else:
        print(json.dumps(_run(args.input, args.out)))


main()
