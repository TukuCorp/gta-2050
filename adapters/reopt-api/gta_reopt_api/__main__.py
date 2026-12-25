"""`python -m gta_reopt_api run|version`, the adapter CLI contract in spec/README.md."""

import os
from typing import Any

from gta_reopt_api import api, kit, onsite_ppa

ENGINE = "API v3"
KEY = "NLR_DEVELOPER_API_KEY"
# Under the run type's 1,500 s timeout, so a slow job is a failed run, not a killed one.
DEADLINE_SECONDS = 1380


def _require_key() -> None:
    key = os.environ.get(KEY, "")
    if key.split() != [key]:  # http.client's error would quote a key with a line break in it
        raise ValueError(
            f"set {KEY} to your own NLR developer key, with no spaces or line breaks "
            "(developer.nlr.gov/signup)"
        )


def _run(inputs: dict[str, Any]) -> kit.Outcome:
    body = onsite_ppa.request(inputs)
    response = onsite_ppa.scrub(api.solve(body, os.environ[KEY], DEADLINE_SECONDS))
    result = onsite_ppa.result(response)
    return kit.Outcome(
        result.normalized,
        response,
        result.warnings,
        engine_version=result.engine_version,
        assumptions=result.assumptions,
    )


def _format_error(exc: Exception) -> str:
    if isinstance(exc, KeyError | TypeError):
        return f"unexpected shape in the REopt response or an input file: {exc!r}"[:4000]
    return str(exc)[:4000]


kit.cli(
    prog="gta_reopt_api",
    run_types=["onsite_ppa"],
    engine_version=ENGINE,
    assumptions=[],
    run=_run,
    prepare=_require_key,
    caught=(OSError, ValueError, api.ApiError, KeyError, TypeError),
    format_error=_format_error,
)
