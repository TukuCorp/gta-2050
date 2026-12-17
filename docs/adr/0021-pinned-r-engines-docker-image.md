# 0021. Pinned Docker image for the R engines (PACTA and TRISK)

Date: 2026-11-23

## Status

Accepted

## Context

The bank flagship (#40) chains two R engines: PACTA for Banks (`r2dii.data`, `r2dii.match`, `r2dii.analysis`, `r2dii.plot`, `pacta.loanbook`) and TRISK (`trisk.model`). Neither has a Python port, and DEC-011 puts both inside one shared Docker image (`ghcr.io/tukucorp/gta-r-engines`) called as a separate process by the hub's Docker runner (`spec/README.md`).

Two constraints shape the image build:

- **Reproducibility and threat T11 (`docs/security/threat-model.md`).** An unpinned base image tag or a moving CRAN mirror or GitHub branch can silently change engine code upstream. Every base image must be pinned by `@sha256:` digest, and every R package must be pinned to an exact version or full commit SHA.
- **Licences and data hygiene (DEC-021).** `trisk.model` is not on CRAN and has no tagged releases; its `LICENSE.md` is GNU GPL-3.0 while its `DESCRIPTION` states `LGPL (>= 3)`, so gta treats it as `GPL-3.0-only` and ships GPL notices and a source offer in the image. Its repository also includes `inst/testdata/` containing NGFS scenario CSVs, which must not remain in the image.

## Decision

- `docker/gta-r-engines/Dockerfile` builds on `rocker/r-ver:4.5.3@sha256:f5a72ffeea7ed592b2a5990f87101beef8ef3cae0e4ff7327088e80368f0aef9` (Ubuntu 24.04 noble) and installs `libuv1t64`, the sole extra runtime shared library needed by the prebuilt `fs` binary.
- Direct CRAN packages (PACTA, `remotes`, `jsonlite`, and `trisk.model`'s direct imports) are listed with exact versions in `docker/gta-r-engines/packages.txt`, installed from the frozen Posit Package Manager snapshot `https://p3m.dev/cran/__linux__/noble/2026-04-23`, and asserted with `packageVersion(pkg) == package_version(expected)` during the build. Transitive CRAN dependencies are fixed by that dated snapshot rather than each listed individually with a version.
- `Theia-Finance-Labs/trisk.model` (version `2.7.0`) is installed from its pinned archive at commit `748ef51fd2d25a8e184a128bb7de71a39657ea85` with `dependencies = FALSE` (its CRAN imports are pinned and installed from the snapshot first), and `trisk.model/testdata` is deleted in the same `RUN` layer so no NGFS data enters any image layer.
- The image writes `/usr/local/share/gta-r-engines/NOTICES.txt` recording the installed package inventory, GPL licence paths (`/usr/local/lib/R/share/licenses/`), and pinned upstream source URLs.
- `.github/workflows/ci.yml` adds an `r-engines-image` job (with `packages: write` scoped to that job only) that builds and smoke-tests the image on every pull request under the hub's hardened container flags (`--network=none --read-only --tmpfs /tmp --cap-drop=ALL --security-opt=no-new-privileges --user 65534:65534`), and pushes to `ghcr.io/tukucorp/gta-r-engines` and prints its `@sha256:` digest on pushes to `main`.
- `tests/conformance/test_images_pinned.py` enforces T11 across every Docker adapter manifest and every `docker/*/Dockerfile` and adjacent `packages.txt`.

## Consequences

- Local Python development and `pytest` need no Docker installation; CI builds and validates the container image.
- The PACTA (#111) and TRISK (#112) manifests will pin the `@sha256:` digest printed by CI after this PR merges to `main`.
- Bumping an R engine or snapshot is its own PR updating `docker/gta-r-engines/packages.txt` (and `CRAN_SNAPSHOT` or base digest as needed), publishing a new digest on `main`, and updating the adapter manifests and golden tests.
- Because the published mixed-licence image includes GPL-licensed software (`R`, `trisk.model`, and GPL CRAN dependencies), it ships `/usr/local/share/gta-r-engines/NOTICES.txt` with the full installed package licence inventory and source offer, while the MIT-licensed hub remains separate by invoking the container as an external process.
