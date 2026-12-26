# 0026. Build in public

Date: 2026-12-17

## Status

Accepted. Revises DEC-019 and amends the workflow trigger timing in ADR 0023 and ADR 0024.

The launch script named below did its one job on 2026-12-17 and was removed on 2026-12-25 (#27); the git history keeps it.

## Context

DEC-019 kept `TukuCorp/gta` private for 1 to 2 months of dogfooding and bundled going public with the v0.1.0 release (M6, February to March 2027 in `plans/2026-11-19-v0.1-build-plan.md`). That model hides issues, pull requests, roadmap updates, and alpha progress until the release is finished.

The maintainer wants `gta` to be built in public. Flipping `TukuCorp/gta` directly is not an option: its private history contains 10 early commits under a work email, `AGENTS.md` forbids rewriting history, and DEC-026 and ADR 0001 require the public `TukuCorp/gta-2050` repository to start from one squashed commit made with the maintainer's personal GitHub noreply identity.

Leaving `.github/workflows/release-please.yml` and `.github/workflows/publish.yml` to activate automatically on export would also cause premature actions during alpha. `.release-please-manifest.json` holds `0.1.0-alpha.1` with no prerelease setting in `release-please-config.json`, so a `push` trigger on `main` would open a `0.1.0` release PR on the first `feat:` or `fix:` commit before the v0.1.0 checks or Zenodo setup are done.

## Decision

Decouple going public from the v0.1.0 release. Development moves to the public `TukuCorp/gta-2050` repository in alpha once the go-public checks pass, with no fixed date.

**Go public (alpha):**

- Agents stage one clean tree with `scripts/launch_public_repo.py prepare` using the personal noreply identity (DEC-026, ADR 0001).
- Tung Ho signs the initial public commit with a `Signed-off-by` trailer (DCO) and pushes `TukuCorp/gta-2050`.
- Tung populates `gta-work/denylist.txt` and the `GTA_DENYLIST` secret; `gitleaks`, the denylist scan, and the data-rights tests (`tests/test_repo_rules.py`, `tests/conformance/test_images_pinned.py`) pass.
- Tung runs `scripts/launch_public_repo.py configure-github` to enable Actions PR creation, the `main` branch ruleset, secret scanning and push protection, the protected `pypi` environment, and a Software Heritage save.
- Tung enables collaborator-only pull requests in GitHub repository settings (not automated by `configure-github`).
- `.github/workflows/release-please.yml` and `.github/workflows/publish.yml` stay `workflow_dispatch`-only after export. Alpha tags continue by manual dispatch.

**v0.1.0 release (M6, #42, February to March 2027 window unchanged):**

- Run the PPA flagship on a real engagement in private `gta-work` and log friction as generic `dogfood` issues.
- Verify a clean-machine `README.md` install and run with a colleague.
- Close all open `dogfood` + `critical` issues and record the demo from the `v0.1.0` tag.
- Register PyPI Trusted Publishing for `TukuCorp/gta-2050`, enable the Zenodo webhook before tagging `v0.1.0`, and switch `release-please.yml` to `push: branches: [main]` and `publish.yml` to `release: types: [published]` in one PR.
- Verify the `.mcpb` bundle with `uvx --from gta-2050 gta serve` after PyPI publishes.

**Governance, private boundaries, and public writing:**

- Once `TukuCorp/gta-2050` is public, Tung merges every PR touching `hub/`, `spec/`, or the Evidence schema (Q-014, `GOVERNANCE.md`); agents merge the rest after review and passing CI. `AI_POLICY.md` still states that v0.1 has agent review only.
- `gta-work` stays private forever for client configs, country data, real-engagement outputs, private notes, and `denylist.txt`.
- Issues, PR bodies, commit messages, review comments, and tracked logs (`activeContext.md`, `lessons.md`) are written for a public reader: no client names or hints, no `gta-work` facts, no employer names, and no denylist terms. Keep private scratch in `gta-work` or a gitignored folder such as `.coop/`. Earlier sections of `activeContext.md` stay untouched (`lessons.md`); this rule applies forward.
- Progress is visible in GitHub Issues, Milestones, Releases, and `docs/game-plan.html`.

## Consequences

- Contributors and practitioners can follow development, file issues, and test alpha tags before v0.1.0 ships.
- `scripts/launch_public_repo.py prepare` drops both workflow trigger flips, so no alpha commit can open a `0.1.0` release PR or trigger PyPI publishing early.
- Every PR touching `hub/`, `spec/`, or the Evidence schema now waits for Tung's merge click during alpha.
- Early visitors will see an alpha codebase before v0.1.0; `README.md` states this plainly.
