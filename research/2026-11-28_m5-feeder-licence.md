# M5 feeder licence: which feeder can the grid flagship bundle?

M5 (#41) is blocked on one decision: which distribution feeder the `opendss-hca` adapter bundles. S7 allows only bundled feeders, and CON-001 allows only data licensed for public redistribution (CC0, CC-BY or public domain) or data gta generates itself.

## What the sources say (read 2026-11-28)

| Source | What it states |
|---|---|
| IEEE PES test feeder resources page[^1] | No licence or redistribution terms for the feeder data. The footer reads "© Copyright 2026 IEEE – All rights reserved" and points to the IEEE Terms and Conditions, which were not read for this note. The page also links other feeder sets (PNNL taxonomy feeders, PG&E prototypical feeders, BetterGrids); their terms were not checked. |
| EPRI OpenDSS on SourceForge, `trunk/Distrib/IEEETestCases/`[^2] | Lists 13Bus, 34Bus, 37Bus and 123Bus in OpenDSS format. No readme or licence in the folder. |
| `dss-extensions/electricdss-tst` `License.txt`[^3] | DSS-Extensions/EPRI BSD-style licence ("Copyright (c) 2008-2024, Electric Power Research Institute, Inc." and "Copyright (c) 2018-2024, DSS-Extensions contributors", three conditions, no endorsement). It covers the repository but does not name the IEEE feeders. |

The design notes call this the "BSD-3 IEEE feeder licence" question. Nothing read today says the IEEE data is BSD-3. The OpenDSS translations ship inside an EPRI BSD-style tree, but IEEE wrote the original data and states only "all rights reserved".

## Options

| | Option | Fits CON-001? | Cost | Risk |
|---|---|---|---|---|
| A | Bundle EPRI's OpenDSS IEEE 13/123 files under EPRI's licence | Unclear: EPRI's licence covers its tree, but IEEE's rights in the data are not addressed | Low | A public repo redistributes data whose owner says "all rights reserved" |
| **B** | **gta writes its own synthetic radial feeder (about 15–30 buses, generic line codes and loads), CC0** | **Yes: "data gta generates itself"** | One script and a DSS file, with a golden test | Less familiar than IEEE 13; utility reviewers can't compare it to published results |
| C | Bundle nothing; the user downloads an IEEE feeder | No conflict, but breaks S7's bundled-only rule | Low | Weakens the shell-command guard and the clean-machine quickstart |
| D | Ask IEEE PES DSAS for written permission | Yes, once granted | External wait (IEEE PES committee; no known turnaround) | The schedule depends on a reply |
| E | Another public feeder set linked from the IEEE page (for example the PNNL taxonomy feeders) | Unknown until its terms are read | Low | The same licence check again |

## Recommendation

**B now, D in parallel.** A gta-generated feeder unblocks M5 with no licence question, which CON-001 allows outright ("data gta generates itself"). If IEEE PES grants permission, add IEEE 13 as a second bundled feeder in v0.2 and compare it against IEEE's published voltages.

Tung decides. Both A and D send something outside the repo (a licence position or a request to IEEE), so neither starts without a yes.

[^1]: https://cmte.ieee.org/pes-testfeeders/resources/
[^2]: https://sourceforge.net/p/electricdss/code/HEAD/tree/trunk/Distrib/IEEETestCases/
[^3]: https://raw.githubusercontent.com/dss-extensions/electricdss-tst/master/License.txt
