"""Q-003 spike: one synthetic PPA-shaped job against the NLR REopt API v3.

Usage: python -X utf8 research/spikes/reopt_ppa_spike.py OUT_DIR
Reads the key from NLR_DEVELOPER_API_KEY (falls back to DEMO_KEY, 10 requests/hour).
All inputs are generated here: a generic commercial load shape and a
made-up time-of-use tariff, at a generic US location.
"""

import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://developer.nlr.gov/api/reopt/stable"
KEY = os.environ.get("NLR_DEVELOPER_API_KEY", "DEMO_KEY")
POLL_SECONDS = 60
MAX_POLLS = 12


def synthetic_load_kw() -> list[float]:
    loads = []
    for hour in range(8760):
        day, hod = divmod(hour, 24)
        weekday = day % 7 < 5
        season = 1 + 0.15 * math.cos(2 * math.pi * (day - 200) / 365)
        occupied = weekday and 8 <= hod < 18
        loads.append(round((400 if occupied else 150) * season, 2))
    return loads


def synthetic_tou_rates() -> list[float]:
    rates = []
    for hour in range(8760):
        day, hod = divmod(hour, 24)
        peak = day % 7 < 5 and 14 <= hod < 20
        rates.append(0.22 if peak else 0.09)
    return rates


def payload() -> dict[str, object]:
    return {
        "Site": {"latitude": 39.74, "longitude": -104.99},
        "ElectricLoad": {"loads_kw": synthetic_load_kw(), "year": 2025},
        "ElectricTariff": {
            "tou_energy_rates_per_kwh": synthetic_tou_rates(),
            "monthly_demand_rates": [12.0] * 12,
            "wholesale_rate": 0.03,
        },
        "PV": {"installed_cost_per_kw": 1400, "max_kw": 2000},
        "ElectricStorage": {
            "installed_cost_per_kwh": 300,
            "installed_cost_per_kw": 600,
        },
        "Financial": {
            "third_party_ownership": True,
            "owner_discount_rate_fraction": 0.07,
            "offtaker_discount_rate_fraction": 0.10,
            "analysis_years": 20,
        },
    }


def call(
    url: str, body: dict[str, object] | None = None
) -> tuple[dict[str, object], str]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.load(resp), resp.headers.get("X-Ratelimit-Remaining", "?")
    except urllib.error.HTTPError as err:
        return {
            "http_error": err.code,
            "body": err.read().decode(errors="replace")[:4000],
        }, "?"


def main(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    body = payload()
    (out_dir / "payload.json").write_text(json.dumps(body), encoding="utf-8")
    started = time.time()
    submitted, remaining = call(f"{BASE}/job/?api_key={KEY}", body)
    print("submit:", json.dumps(submitted)[:500], "| requests left:", remaining)
    run_uuid = submitted.get("run_uuid")
    if not run_uuid:
        sys.exit(1)
    for _ in range(MAX_POLLS):
        time.sleep(POLL_SECONDS)
        results, remaining = call(f"{BASE}/job/{run_uuid}/results/?api_key={KEY}")
        status = results.get("status", results.get("http_error"))
        print(f"{time.time() - started:.0f}s status={status} requests left={remaining}")
        if status != "Optimizing...":
            (out_dir / "results.json").write_text(json.dumps(results), encoding="utf-8")
            return
    sys.exit(2)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
