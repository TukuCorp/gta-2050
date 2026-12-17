"""Re-record the REopt adapter's golden files from one live job on synthetic inputs.

Usage: python -X utf8 scripts/record_reopt_golden.py
Writes tests/golden/reopt-api/request.json (the job the adapter builds) and response.json (the
API's results with the echoed key and user id removed). Uses NLR_DEVELOPER_API_KEY if set,
else DEMO_KEY (a few requests an hour per IP); one job costs about ten requests.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "golden" / "reopt-api"
SCHEMA = ROOT / "adapters" / "reopt-api" / "schemas" / "onsite_ppa.input.json"
sys.path[:0] = [str(ROOT), str(ROOT / "adapters" / "reopt-api")]

from gta_reopt_api import api, onsite_ppa  # noqa: E402

from hub.staging import with_defaults  # noqa: E402


def main() -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    golden = json.loads((GOLDEN / "onsite_ppa.input.json").read_text(encoding="utf-8"))
    inputs = with_defaults(schema, golden)  # as the hub stages them
    for field in ("load_profile", "tou_rates"):
        inputs[field] = str(GOLDEN / inputs[field])
    body = onsite_ppa.request(inputs)
    key = os.environ.get("NLR_DEVELOPER_API_KEY") or "DEMO_KEY"
    results = onsite_ppa.scrub(api.solve(body, key, deadline_seconds=1200))
    (GOLDEN / "request.json").write_text(json.dumps(body), encoding="utf-8")
    (GOLDEN / "response.json").write_text(json.dumps(results), encoding="utf-8")
    print("status:", results.get("status"))


if __name__ == "__main__":
    main()
