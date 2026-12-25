# 0033. pandapower as an adapter-only dependency

Date: 2026-12-24

## Status

Accepted

## Context

M9 needs one tool to go from listed to wrapped (#9). `pandapower` (BSD-3-Clause) leads the catalog with 12 of 12 points. The OpenDSS adapter already covers hosting capacity on radial feeders, so a second grid engine should answer a different question: does a meshed grid stay within its limits when any one line is lost (N-1 security)?

pandapower needs pandas, scipy, networkx and pandera. It can also load whole networks from JSON, Excel or pickle files. Pickle files can run code, and its JSON reader rebuilds Python objects named in the file.

## Decision

- The adapter pins `pandapower==3.5.6` in `adapters/pandapower-n1/requirements.in` and its hash-pinned `requirements.lock`, compiled as ADR 0011 describes. The hub, dev and test environments do not install it.
- The user's grid comes in as two CSV files, one of buses and one of lines. The adapter reads them with Python's `csv` module and checks every value. It never calls pandapower's own file readers.
- The first run type covers lines at one voltage level. Transformers and generator outages wait until someone needs them, and the adapter's limitations say so.
- An outage that cuts off a bus is always reported as a violation. pandapower solves the rest of the grid and leaves that bus out of its results, so a check on voltages alone would call the outage secure.
- The power flow stops at 10 W of mismatch and 50 iterations. pandapower's defaults, 0.01 W and 10, fail on sound grids: a 1 m bus coupler at 400 kV already puts rounding noise above 0.01 W.
- `not_converged` means the engine found no solution, not that none exists. It counts as insecure.

## Consequences

- The adapter environment is large, about 350 MB, and its first build took about three minutes on the maintainer's Windows machine. CI's test job installs it on every run.
- `max_i_ka` is one rating per line; a separate emergency rating after an outage would need a schema change.
- An engine bump is its own PR: recompile the lock, rerun the golden test and explain any change in `tests/golden/pandapower-n1/`.
- No playbook used the adapter at first, so the catalog listed it as wrapped. The `grid-n1-security` playbook (#9, 2026-12-25) made it certified.
