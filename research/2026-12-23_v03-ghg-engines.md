# GHG engines for v0.3 (2026-12-23)

**Status, 2026-12-25:** Tung put GHG off to a much later version, along with decision V3-1 and the named practitioner. Nothing waits on them now. The scores below stand as judged on 2026-12-23.

**Answer:** the open GHG field has one engine worth building on, `pymrio`. It computes footprints by region and sector, which an adapter could apply to a company's spending to estimate its supply-chain (scope 3) emissions. It scores 9, one point short of a wrap candidate, because the rubric gives no credit for a flagship that does not exist yet. For cities there is no open engine to wrap: the maintained projects are web applications. v0.3's start condition is therefore **not met today**, and whether it is met turns on one decision, V3-1 below.

## v0.3 start conditions

From `docs/v0.2-plan.html` (V2-5):

| Condition | State on 2026-12-23 |
|---|---|
| M9 has run two monthly cycles | 0 of 2. The job is ADR 0032; the first runs are due 2027-01-02 and 2027-02-02 |
| One open GHG engine scores as a wrap candidate (10 or more) | Not met. Best company or city inventory engine: `pymrio`, 9. The SBTi tool scores 10 but rates portfolios against targets; it does not compute an inventory |
| A practitioner wants to cite the report | Not known. Only the maintainer can answer it |

## Scores

Rubric and bands as in `catalog/README.md`: alive, licence, interface, synthetic data, flagship fit, cost to run. Alive and licence come from each repository's git history and licence file. The last column is the same score if a GHG flagship counted for fit.

| Tool | Covers | A | L | I | S | F | C | Score | With a GHG flagship |
|---|---|---|---|---|---|---|---|---|---|
| SBTi Temperature Alignment tool | portfolio temperature score, not an inventory | 1 | 2 | 2 | 2 | 1 | 2 | **10** | 10 |
| pymrio | region and sector footprints, usable for spend-based scope 3 | 2 | 1 | 2 | 2 | 0 | 2 | **9** | 11 |
| eCalc | oil and gas production only | 2 | 1 | 2 | 2 | 0 | 1 | **8** | 9 |
| bonsai_ipcc | national inventory, no energy sector | 0 | 2 | 2 | 2 | 0 | 2 | **8** | 9 |
| useeior (Cornerstone fork) | US sector footprints, usable for spend-based scope 3 | 0 | 2 | 2 | 2 | 0 | 1 | **7** | 9 |
| CityCatalyst | city inventory | 2 | 1 | 1 | 1 | 0 | 1 | **6** | 8 |
| Kausal Paths | city scenarios | 2 | 1 | 1 | 1 | 0 | 1 | **6** | 8 |

Fit follows the Q-006 precedent, where Brightway scored 0 because it serves none of the three flagships. The SBTi tool scores 1 because it rates the same loan books as the bank flagship. In the last column fit is 2 for a tool that could be the flagship's engine and 1 for a narrower one.

## What was checked

- **pymrio 0.8.0** installs from PyPI and computed a footprint on the six-region synthetic table it ships. Released 2026-12-15. The licence file is the LGPL-3.0 without its title line, so the script asks for review.
- **bonsai_ipcc 0.5.3** installs on Python 3.11, not on 3.13. It has the agriculture, industry and waste volumes of the IPCC guidelines and **no energy volume**, so it cannot produce a city or company inventory alone. Its last commit was 2025-09-10.
- **useeior**: the US EPA archived its repository in December 2026. The list still links there, and the archiving commit makes it look alive. The fork in the `cornerstone-data` organisation has had no commit on its main branch since 2025-11-11.
- **eCalc, the SBTi tool, CityCatalyst and Kausal Paths** were scored from their repositories and not run.
- **GHGPy** gets no score. Its [licence](https://github.com/iClimate/ghgpy/blob/main/LICENSE) has allowed only non-commercial use since 2026-01-10 and names paid consulting as commercial. Its README badge still says MIT, and `scripts/catalog.py` made the same mistake until this note.
- **Not scored:** `ghg-cprg` (one region's report, not an engine) and the many small single-author calculators on GitHub.

## Limits of a pymrio adapter

- pymrio is a calculator. The answer depends on the input-output table a user brings.
- **EXIOBASE 3.9** is non-commercial: its [Zenodo record](https://zenodo.org/records/15689391) says commercial licences are still being developed. A consultant could not use it for paid work, and gta cannot ship it.
- The licence of the OECD tables was not confirmed. Check it before any adapter work.
- Golden tests would use a table gta generates (CC0), as for the feeder and the loan book. The table inside pymrio is LGPL.

## V3-1: does a planned flagship count for fit?

As written, the condition cannot be met by any copyleft GHG engine, however good, because fit is 0 until the flagship exists.

- **A. Keep the rubric (today's state).** v0.3 waits for a permissive, well-maintained GHG engine. None exists.
- **B. Count corporate GHG as a planned flagship once a named practitioner wants the report (recommended).** DEC-004 already names corporate GHG as deferred. `pymrio` then scores 11. This ties the second condition to the third, so work starts only with a real user.
- **C. Drop the score condition for v0.3.** Simple, but it gives up the check that stops gta from wrapping a tool nobody needs.

Also recommended: start v0.3 with corporate GHG only, and leave city GHG listed until a city engine exists outside a web application.
