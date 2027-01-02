# Third-party notices

gta is MIT-licensed. It bundles no third-party code in the Python hub. The engines below are called as separate processes or containers, and each adapter records its upstream licence.

One gta file is not MIT: `adapters/trisk/run.R` is GPL-3.0-only (its SPDX header says so), because it loads trisk.model in-process inside the `gta-r-engines` container. The hub and every other adapter stay MIT and reach it only by starting that container.

| Engine / Package | Version / Pin | Licence | Source | Note |
|---|---|---|---|---|
| r2dii.data | 0.6.1 | CC0 | https://github.com/RMI-PACTA/r2dii.data | Synthetic demo data; inside `gta-r-engines` |
| r2dii.match | 0.4.1 | MIT | https://github.com/RMI-PACTA/r2dii.match | Inside `gta-r-engines` |
| r2dii.analysis | 0.5.3 | MIT | https://github.com/RMI-PACTA/r2dii.analysis | Inside `gta-r-engines` |
| r2dii.plot | 0.5.2 | MIT | https://github.com/RMI-PACTA/r2dii.plot | Inside `gta-r-engines` |
| pacta.loanbook | 0.1.1 | MIT | https://github.com/RMI-PACTA/pacta.loanbook | Inside `gta-r-engines` |
| trisk.model | 2.7.0 (`748ef51fd2d25a8e184a128bb7de71a39657ea85`) | GPL-3.0-only | https://github.com/Theia-Finance-Labs/trisk.model | `LICENSE.md` is GPL-3.0 while `DESCRIPTION` states `LGPL (>= 3)`; treated as GPL-3.0-only. Called only as a separate process; `inst/testdata` removed from the image (DEC-021); GPL notices and source offer ship at `/usr/local/share/gta-r-engines/NOTICES.txt` |
| R (`rocker/r-ver`) | 4.5.3 | GPL-2 \| GPL-3 | https://www.r-project.org/ | Inside `gta-r-engines` only; full GPL texts at `/usr/local/lib/R/share/licenses/` |
| Other CRAN packages in `gta-r-engines` | Snapshot `2026-04-23` | Mixed (MIT, GPL-2/3, BSD, etc.) | https://p3m.dev/cran/2026-04-23 | Direct imports are pinned in `docker/gta-r-engines/packages.txt` and transitive dependencies are fixed by the dated snapshot. The image's `/usr/local/share/gta-r-engines/NOTICES.txt` lists every installed package and its licence (the dependency tree includes GPL-licensed packages such as `zoo`, `ggrepel`, `Rcpp`, and `bit64`) |
| PySAM / SSC | 8.0.0 | BSD-3-Clause | https://github.com/NatLabRockies/pysam | Bundles LGPL NLopt and lp_solve |
| OpenDSS / DSS-Python | 0.15.7 | BSD-3-Clause | https://github.com/dss-extensions/DSS-Python | Adapter-only dependency (`adapters/opendss-hca`, ADR 0025); bundles LGPL KLUSolve |
| pandapower | 3.5.6 | BSD-3-Clause | https://github.com/e2nIEE/pandapower | Adapter-only dependency (`adapters/pandapower-n1`, ADR 0033) |
| pvlib python | 0.16.1 | BSD-3-Clause | https://github.com/pvlib/pvlib-python | Adapter-only dependency (`adapters/pvlib`, ADR 0036) |
| windpowerlib | 0.2.2 | MIT | https://github.com/wind-python/windpowerlib | Adapter-only dependency (`adapters/windpowerlib`, ADR 0037) |
| oemof-solph | 0.6.7 | MIT | https://github.com/oemof/oemof-solph | Adapter-only dependency (`adapters/oemof-solph`, ADR 0038) |
| HiGHS (`highspy`) | 1.16.1 | MIT | https://github.com/ERGO-Code/HiGHS | LP solver pinned alongside `oemof-solph` (`adapters/oemof-solph`, ADR 0038) |
| TESPy (`tespy`) | 0.12.2 | MIT | https://github.com/oemof/tespy | Adapter-only dependency (`adapters/tespy`, ADR 0039) |
| CoolProp | 8.1.0 | MIT | https://github.com/CoolProp/CoolProp | Thermophysical property library pulled by `tespy` (`adapters/tespy`, ADR 0039) |
| pandapipes | 0.18.0 | BSD-3-Clause | https://github.com/e2nIEE/pandapipes | Adapter-only dependency (`adapters/pandapipes`, ADR 0040) |
| REopt.jl | contingency | Apache-2.0 | https://github.com/NatLabRockies/REopt.jl | Contingency only; the hosted API is the default |
| OpenSustain.tech list | commit in `catalog/list-commit.txt` | CC-BY-4.0 | https://github.com/protontypes/open-sustainable-technology | Names, links and categories in `catalog/catalog.csv`, adapted (ADR 0030) |

REopt® is a registered mark. gta is not endorsed by NLR, formerly NREL. PACTA and TRISK are projects of their respective stewards (RMI, Theia Finance Labs); gta is independent and not endorsed by them.

## Data never committed

IEA WEO/NZE scenario data, substantial parts of NGFS scenarios and Asset Impact ABCD data are not in this repository or in the `gta-r-engines` image, and must not be added.
