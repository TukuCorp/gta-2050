# 0004. REopt runs through the hosted NLR API, not local REopt.jl

Date: 2026-11-14

## Status

Accepted

## Context

REopt can run locally as the Julia package REopt.jl, which needs Julia, a solver and a heavy Docker image, or through the hosted REopt API v3 at `developer.nlr.gov`, which needs a free API key per user. The PPA launch flagship depends on it (Q-011). The Q-003 spike on 2026-11-14 showed the hosted API accepts custom hourly loads and tariffs, PV, storage and two-party ownership, and solves an on-site PPA case in about 3 minutes (`research/2026-11-14_q003-reopt-api-ppa-spike.md`).

## Decision

The REopt adapter calls the hosted API with the user's own key. Local REopt.jl in Docker remains a documented fallback (ALT-005) and is not built unless the hosted API is withdrawn or changes in a way that breaks the flagship.

## Consequences

- Users install nothing beyond Python for the PPA flagship.
- Every REopt run depends on an outside service: its uptime, its 1,000 requests/hour key limit, and its renamed domain (DEC-011). Hosted-API golden tests run nightly as drift checks, never as merge gates (DEC-015).
- The adapter must strip the `api_key` and `user_uuid` fields the API echoes before writing the Evidence record.
- REopt returns the PPA price as an output, not an input. Pricing a fixed offer, and any offsite or virtual PPA, falls to PySAM in the PPA playbook.
