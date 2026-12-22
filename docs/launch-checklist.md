# Launch checklist

gta is built in public (ADR 0026). Going public and releasing v0.1.0 are two gates: Gate 1 opens the repo as soon as its checks pass; Gate 2 releases v0.1.0 (milestone M6, #2) in the February–March 2027 window.

The bank flagship (`pacta`, `trisk`, `bank-transition-risk`) and its Docker image move to v0.2 (Tung, 2026-12-06), where it is in beta (#4).

Each row names who runs it and how to verify it. The PRD rows come from the gate in `docs/prd.html` (DEC-019).

## Gate 1: go public

- [ ] **Denylist filled** · Owner: Tung · Check: `gta-work/denylist.txt` and the `GTA_DENYLIST` secret hold the client names; `scripts/launch_public_repo.py prepare` refuses an empty denylist.
- [ ] **Public repo starts from one clean commit (DEC-026)** · Owner: Agents · Check: create `TukuCorp/gta-2050` from one squashed commit authored with the personal noreply identity (`scripts/check_author.py`).
- [ ] **You sign the initial public commit (DCO)** · Owner: Tung · Check: initial public commit carries Tung's `Signed-off-by` trailer with the personal noreply email.
- [ ] **History scan clean: gitleaks + denylist** · Owner: Agents · Check: CI `scan` job passes on the public repo's full history.
- [ ] **Data-rights check clean** · Owner: Agents · Check: `pytest tests/test_repo_rules.py tests/conformance/test_images_pinned.py -q` passes with zero proprietary scenario files or licences.
- [ ] **GitHub rulesets and branch protection enabled** · Owner: Tung · Check: run `scripts/launch_public_repo.py configure-github` and enable branch protection / rulesets on `main`, secret scanning, push protection, and collaborator-only PRs on `TukuCorp/gta-2050` (DEC-017).
- [ ] **Software Heritage archive saved** · Owner: Tung · Check: submit `https://github.com/TukuCorp/gta-2050` via Save Code Now after the public push (DEC-022).

After Gate 1, Q-014 applies: Tung merges every PR touching `hub/`, `spec/` or the Evidence schema.

## Gate 2: v0.1.0 release (M6, #2)

- [ ] **Launch flagship used on a real engagement** · Owner: Tung · Check: PPA workflow run in private `gta-work` with friction logged as generic `dogfood` issues.
- [ ] **Colleague runs it from the README, clean machine** · Owner: Tung · Check: a colleague follows `README.md` on a fresh machine through `gta doctor` and one `onsite-ppa` run.
- [ ] **No open dogfood + critical issues** · Owner: Agents · Check: GitHub issue search `is:open label:dogfood label:critical` returns zero results.
- [ ] **Demo recorded from a tagged release** · Owner: Agents · Check: walkthrough recorded against the `v0.1.0` tag, not an untagged branch.
- [ ] **PyPI Trusted Publishing configured** · Owner: Tung · Check: create the protected `pypi` environment (required reviewer: Tung), register `TukuCorp/gta-2050` / `publish.yml` / `pypi` on PyPI, and switch `.github/workflows/publish.yml` to `release: types: [published]` (ADR 0024).
- [ ] **Zenodo webhook enabled before first public release** · Owner: Tung · Check: toggle `TukuCorp/gta-2050` on in Zenodo before tagging `v0.1.0` so the first release mints the concept and version DOIs (DEC-022); confirm `"The gta Authors"` vs personal author/ORCID in `CITATION.cff` and `.zenodo.json`.
- [ ] **Release Please enabled on `main`** · Owner: Tung · Check: allow GitHub Actions to open pull requests and switch `.github/workflows/release-please.yml` to `push: branches: [main]` (ADR 0023).
- [ ] **`.mcpb` bundle verified after PyPI publish** · Owner: Tung · Check: build `dist/gta-2050-0.1.0.mcpb` with `python scripts/build_mcpb.py` and install it in a desktop MCP client (confirms `uvx --from gta-2050 gta serve` works once PyPI is live).
