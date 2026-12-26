# 0036. pvlib as an adapter-only dependency

Date: 2026-12-26

## Status

Accepted

## Context

M9 wraps the tools at the top of the catalog (#9). `pvlib-python` (BSD-3-Clause) scores 11 of 12, the best of the tools not wrapped yet. It answers a question gta could not answer without an API key: how much electricity does a PV system make, hour by hour? Those hours are what `pysam` needs to price a PPA.

The other candidates scored 10:

| Tool | Why not now |
|---|---|
| PyPSA | 801 MB and 50 packages, against 234 MB and 13 for pvlib, and every user pays that in the first `gta doctor`. Its planning models need far more input. |
| Calliope | Needs Python 3.12; gta supports 3.11 |
| oemof-solph | Needs a solver installed separately |
| HOPP | Some of its dependencies have no wheels, which adapter environments require |
| SBTi Temperature Alignment tool | Implements version 1.0 of a method; two authors in the last year |

`pysam` already contains SAM's PVWatts, so a second run type there could have given a yield too. A separate engine lets each check the other.

## Decision

- The adapter pins `pvlib==0.16.1` and `pandas==3.1.2`, which it calls directly, in `adapters/pvlib/requirements.in` and its hash-pinned `requirements.lock`, compiled as ADR 0011 describes. The hub, dev and test environments do not install it.
- The one run type, `pv_yield`, calls pvlib's own PVWatts chain for a fixed-tilt array on an open rack.
- The user supplies the weather as an EPW file. The adapter makes no network calls.
- The adapter reads the file with Python's `csv` module and checks every value it uses. pvlib's reader would take EPW's codes for a missing value, such as 9999 W/m², as real sunlight.
- EPW sunlight values are averages over the hour before the time given, so the sun is placed at the middle of that hour.
- Some publishers' hours are off the sun. Global sunlight must equal direct sunlight times the cosine of the zenith angle plus diffuse sunlight. Of 20 public EPW files, 15 meet that to within 0.5 % over the year. The other five miss by 2.9 to 7.3 %, and shifting the sun by 30 or 40 minutes brings them within 1 %. An error of 40 minutes moves the yield of a west-facing array at 30° tilt by 6 to 8 %. The adapter refuses a file that misses by more than 1.5 % and names the shift that fits; the user sets it in `sun_time_shift_minutes`, so the Evidence records it. All 20 files miss by at least 1.7 % when they are 20 minutes off, so only smaller errors pass.
- The expected numbers come from SAM's PVWatts, an independent engine, which the test runs on the same file. The year must agree within 1 % and the hours within 3 % on average.

## Consequences

- The test weather is synthetic. `scripts/synthetic_weather.py` generates it, so the repository holds no 1.2 MB weather file.
- Ground-measured weather files can miss the balance by more than 1.5 % without a time error, and the adapter refuses those. Raise the limit when someone brings such a file.
- Row-to-row shading, trackers, roof-mounted and bifacial modules wait until someone needs them; the adapter's limitations say so.
- The `solar-yield-ppa` playbook runs the adapter and then `pysam`, so the catalog lists it as certified.
- An engine bump is its own PR: recompile the lock and rerun the comparison with SAM.
