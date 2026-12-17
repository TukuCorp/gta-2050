# Q-006: funnel size and rubric calibration (2026-11-14)

**Answer:** after the category filter the funnel holds **957** reviewed projects, and about **600** of them are alive. The rubric weights rank well: every flagship engine scores 10–12 out of 12. Three things need fixing before the funnel is automated: licence detection, the maintainer threshold, and OST's coverage gaps. The data licence is also not what DEC-016 assumed.

## Source

ecosyste.ms OST API, `GET /api/v1/projects?reviewed=true`, pulled 2026-11-14: 2,836 reviewed projects. Scripts: `research/spikes/ost_fetch.py` and `research/spikes/ost_funnel.py`. The raw download is not committed: it contains committer names and emails, which the fetch script reduces to counts.

## Funnel

| Stage | Projects |
|---|---|
| Reviewed in OST | 2,836 |
| Category filter (below) | 957 |
| Pushed in the last 12 months, not archived | 627 |
| More than 2 committers in the last year | 379 |
| Licence GitHub recognises as open (OSI or CC) | 289 (218 permissive) |

Category filter, mapping DEC-016's list onto OST's categories: all of Energy Systems, Renewable Energy, Energy Storage, Emissions and Industrial Ecology, plus the sub-categories Sustainable Investment, Buildings and Heating, Mobility and Transportation, Production and Industry, and Integrated Assessment and Climate Policy.

The last two stages are not safe to automate (see below), so the realistic triage pool is the ~600 alive projects. At the planned 2–3 wraps a month, almost all of them stay `listed`. Listing is therefore the main public output of the funnel, as DEC-016 expected.

## 20 known tools, hand-scored

Rubric (DEC-016), 0–2 each: **A**live, **L**icence, **I**nterface, **S**ynthetic data, **F**it to a flagship, **C**ost to run. Activity and licence come from the OST data and the GitHub licence API; the rest is judgment.

| Tool | In OST reviewed? | Auto filters | A | L | I | S | F | C | Total |
|---|---|---|---|---|---|---|---|---|---|
| PySAM / SSC | yes | pass | 2 | 2 | 2 | 2 | 2 | 2 | 12 |
| OpenDSS (DSS-Python) | **no** | — | 2 | 2 | 2 | 2 | 2 | 2 | 12 |
| pandapower | unreviewed only | — | 2 | 2 | 2 | 2 | 2 | 2 | 12 |
| REopt (API, REopt.jl) | API repo only | **dropped**: licence "other" | 2 | 2 | 2 | 2 | 2 | 1 | 11 |
| pvlib | yes | pass | 2 | 2 | 2 | 2 | 1 | 2 | 11 |
| PACTA (r2dii) | yes | **dropped**: licence "other", 2 committers | 1 | 2 | 2 | 2 | 2 | 1 | 10 |
| PyPSA | yes | pass | 2 | 2 | 2 | 2 | 1 | 1 | 10 |
| Calliope | yes | pass | 2 | 2 | 2 | 2 | 1 | 1 | 10 |
| oemof-solph | yes | **dropped**: no licence detected (MIT) | 2 | 2 | 2 | 2 | 1 | 1 | 10 |
| HOPP | yes | **dropped**: 2 committers | 1 | 2 | 2 | 2 | 2 | 1 | 10 |
| TRISK | **no** (uncategorised) | — | 1 | 1 | 2 | 2 | 2 | 1 | 9 |
| PowerModels.jl | yes | **dropped**: licence "other" (BSD-style) | 2 | 2 | 2 | 2 | 0 | 1 | 9 |
| Temoa | yes | pass | 2 | 2 | 2 | 1 | 1 | 1 | 9 |
| Brightway | yes | pass | 2 | 2 | 2 | 1 | 0 | 2 | 9 |
| EnergyPlus | **no** | — | 2 | 2 | 2 | 2 | 0 | 1 | 9 |
| windpowerlib | yes | dropped: no push in 12 months | 0 | 2 | 2 | 2 | 1 | 2 | 9 |
| GenX | yes | pass | 2 | 1 | 2 | 2 | 1 | 0 | 8 |
| PUDL | yes | pass | 2 | 2 | 1 | 1 | 1 | 1 | 8 |
| MESSAGEix | yes | pass | 2 | 2 | 2 | 1 | 0 | 0 | 7 |
| OSeMOSYS | yes | dropped: core repo inactive | 0 | 2 | 1 | 2 | 0 | 1 | 6 |

Scoring notes: copyleft scores 1, because DEC-021 calls GPL engines as separate processes. Cost scores 0 when a paid licence is needed in practice (GAMS for MESSAGEix, a commercial solver for large GenX runs). Fit is 0 when the tool serves none of the three flagships.

## Calibration findings

1. **The weights work.** The six flagship engines (PySAM, REopt, OpenDSS, pandapower, PACTA, TRISK) score 9–12, and tools with no flagship use score 6–9. Suggested bands: **10+ wrap candidate, 8–9 listed, below 8 listed with a note**. No weight changes are needed.
2. **GitHub licence detection is unreliable.** It misread 4 of the 20 (REopt.jl is Apache-2.0, r2dii is MIT, PowerModels is BSD-style, oemof is MIT). In the filtered set, 162 projects show "other" and 104 show none. Licence must be read from the LICENSE file, and "other" or none should send a project to review, never exclude it.
3. **">2 maintainers" is too strict as a gate.** It drops PACTA and HOPP, which are maintained by institutions with small core teams. Keep it as a 0–2 score (1 or 2 committers = 1), not a filter.
4. **OST misses flagship engines.** OpenDSS and TRISK, core engines for two of the three flagships, are not in the reviewed list, and neither are EnergyPlus or GridLAB-D. pandapower is present but unreviewed. The supplementary sources in DEC-016 (the Open Energy Modelling Initiative list and the NREL/NLR, LF Energy, OS-Climate and RMI/2DII orgs) are required, plus a hand-kept seed list.
5. **The data licence differs from DEC-016.** The curated OpenSustain.tech list (`protontypes/open-sustainable-technology`) is CC-BY-4.0, but ecosyste.ms API data is **CC-BY-SA-4.0**. A `catalog/` built from the API must carry CC-BY-SA attribution and share-alike terms for that folder, separately from the MIT code. The other option is to seed from the CC-BY curated list and use the API only for live activity checks that are not committed. Record the choice in an ADR before the v0.2 funnel starts.
