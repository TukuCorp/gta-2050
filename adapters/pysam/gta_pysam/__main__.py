"""`python -m gta_pysam run|version`, the adapter CLI contract in spec/README.md."""

import csv
import json
import math
import re
from pathlib import Path
from typing import Any, cast

from gta_pysam import kit, single_owner

HOURS = 8760
INDEX = re.compile(r"0|[1-9][0-9]*")


def _pointed(path: str, pointer: str) -> list[float]:
    try:
        value: Any = json.loads(Path(path).read_text(encoding="utf-8-sig"))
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
        with open(inputs["generation_profile"], encoding="utf-8-sig", newline="") as f:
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


def _run(inputs: dict[str, Any]) -> kit.Outcome:
    result, raw, warnings = single_owner.run(inputs, _generation(inputs))
    return kit.Outcome(result, _finite(raw), warnings)


kit.cli(
    prog="gta_pysam",
    run_types=["ppa_single_owner"],
    engine_version=single_owner.VERSION,
    assumptions=single_owner.ASSUMPTIONS,
    run=_run,
)
