# Gap Analysis: Design-phase blind spots for a first-time, non-engineer OSS maintainer

**Date:** 2026-10-27
**Scope:** The current gta design: `research/2026-10-26_green-transition-anything-brainstorm.md` (DEC-001 to DEC-020, Q-001 to Q-010), `docs/game-plan.html` (steps 0 to 8, go-public gate), `AGENTS.md`, `CLAUDE.md`, `docs/agents/*`, `README.md` and `LICENSE`. These are checked against outside research on OSS legal and licensing, maintainer practice, and the MCP and upstream-engine ecosystem.
**Sources:** `research/2026-10-27_design-gaps-legal.md`, `research/2026-10-27_design-gaps-oss.md` and `research/2026-10-27_design-gaps-mcp.md`. Every outside claim below is traced to a URL in those files. Claims marked [unverified] there are flagged here too.
**Status:** Draft for review

---

## Executive Summary

The plan is strong on process: issue-first git workflow, contracts before code, anti-slop rules, the private-then-public split and the two-tier agent setup. Those are things most first-time maintainers miss, and you already have them. The gaps are elsewhere: **legal ownership, facts about the outside world that have changed since the plan was written, accountability when no human reads the code, and the plumbing that turns "public repo" into "cited work."**

There are **3 critical gaps**:

1. The employer's written consent for the release (superseded 2026-11-14 by DEC-026: no consent needed).
2. The long-job design depends on MCP Tasks, which the Python SDK does not support today.
3. The launch scope: three flagships on three runtimes in about 8 weeks, starting from zero code.

There are also 8 high gaps, including two that change decisions: NREL has been renamed (its old API domain no longer resolves), and PowerMCP has no hosting-capacity tool.

Recommendation: fix the three critical gaps and update DEC-005, DEC-006 and DEC-011 before step 3 (glossary and ADRs). Everything else slots into steps 0, 4, 5 and 7 of the existing game plan.

---

## Current Capabilities (What We Have)

| Capability | Status | Key Surfaces |
|---|---|---|
| Product decisions and scope | Mature | `research/2026-10-26_green-transition-anything-brainstorm.md` (DEC-001 to DEC-020) |
| Visual game plan and go-public gate | Mature | `docs/game-plan.html` (+ published artifact) |
| Agent rulebook, two-tier workflow | Working (not yet dry-run) | `AGENTS.md`, `CLAUDE.md`, `docs/agents/task-brief.md`, `docs/agents/handoff.schema.json` |
| Git and release workflow | Planned | DEC-017; nothing in `.github/` yet |
| Licence and README | Partial | `LICENSE` (MIT, "Copyright (c) 2026 TukuCorp"), `README.md` ("Built with support from <employer>") |
| Community files (CONTRIBUTING, CoC, SECURITY, templates) | Planned | DEC-017, game-plan step 0 |
| CI, denylist pre-commit, gitleaks | Missing | `activeContext.md` review lists them as not done |
| `gta-work` private repo | Missing | DEC-019 |
| Contracts (`spec/adapter.yaml`, Evidence schema) | Planned | DEC-010, DEC-013, game-plan step 5 |
| Long-running job design | Planned, on a shaky base | DEC-005, CON-003 (MCP Tasks) |
| Upstream feasibility spikes | Planned | Q-003 (REopt), Q-004 (PowerMCP) |
| Legal, IP and data-rights review | Missing | Q-001 (framed as a "heads-up"), Q-002 (licences only) |
| Citation, distribution, docs site, launch metrics | Missing | Not mentioned in any file |
| Threat model / security design | Missing | Only `SECURITY.md` is planned |
| AI-authorship policy and human accountability | Partial | `Assisted-by:` trailer (DEC-020); no public AI policy |

---

## Target State

> Before `/plan` (game-plan step 8), the design covers everything that would otherwise surface as a launch-blocker, a takedown, a broken demo or an embarrassing public correction. A maintainer who does not read code can trust the result. That means:
> - The legal right to publish is in writing.
> - Every external dependency is checked against current facts.
> - Data and licence obligations are known.
> - The security posture is written down.
> - Human accountability for AI-written code is explicit.
> - The repo is built to be cited (DOI, citation file), installed (by event audiences) and measured from launch day.

Assumption: "end plan" in the request means the brainstorm's desired state and the go-public gate, and "HTML artifact" means `docs/game-plan.html`.

---

## Gap Analysis

### GAP-01: Written permission from the employer, and who legally owns the code

> **Superseded 2026-11-14 (DEC-026):** Tung's employment contract does not cover personal tool creation. gta names no employer, uses a personal identity and is written fresh, so no consent is needed. Ownership is recorded in `docs/adr/0001-ownership-and-provenance.md`.

**Severity:** CRITICAL. Without it, the public launch can be forced into a takedown after the event, which is the exact failure Q-001 warns about.

**Current state:** Q-001 asks whether the employer "needs to sign off" and defaults to "send a heads-up". `README.md` already names the employer ("Built with support from <employer>"). `LICENSE` names "TukuCorp" as copyright holder.

**Why it matters:** Employment contracts usually contain an IP-assignment clause. Work that is "related to the employer's business" or "derived from work product" is the case where those clauses bite, and climate advisory is the employer's business. A heads-up is not consent. Separately, putting a company's name in your README implies endorsement and needs approval of the exact wording. A copyright notice naming "TukuCorp" is fine as a label, but if TukuCorp is not a registered legal entity, the legal owner is still you (or your employer). (`research/2026-10-27_design-gaps-legal.md` §5–6; general guidance, not legal advice.)

**What's needed:**
- Change Q-001's default from "heads-up" to **written consent** (an email from an authorised person) that (a) the employer disclaims or licenses any rights in gta's code and patterns, (b) consents to the MIT release, and (c) approves the exact README wording.
- Read your own employment agreement's IP clause before asking.
- Decide the copyright line: "The gta Authors", your name, or a real legal entity.
- Add the consent to the go-public gate as a hard item, replacing "employer heads-up sent".

**Existing assets to reuse:** Q-001 text and the gate list in `docs/game-plan.html`; CON-002 ("code is written fresh") is already your strongest argument.

**Effort estimate:** No code. 1 email plus 1 short ADR (`docs/adr/0001-ownership-and-licence.md`). Calendar time depends on the employer's response, so start it now.

---

### GAP-02: The long-job design depends on MCP Tasks, which the Python SDK doesn't support

**Severity:** CRITICAL. DEC-005 and CON-003 make job handles via "MCP Tasks" the answer for slow REopt and TRISK runs, and today that path doesn't exist in the chosen stack.

**Current state:**
- DEC-005: "Slow runs use MCP Tasks job handles + idempotency keys."
- CON-003: calls must return job handles.
- The game plan shows "job handles + idempotency (MCP Tasks)" in the hub box.

**Why it matters:**
- The official Python SDK `mcp` 2.0.0 (2026-07-28; latest 2.3.0) removed the old experimental Tasks API. Its release notes list the new Tasks extension (SEP-2663) as a known gap.
- The only Python implementation found is a third-party FastMCP package [unverified].
- The same spec release made the protocol stateless: no `initialize` handshake, no session IDs.
- It also deprecated Sampling, Roots and Logging, and SDK v2 renamed `FastMCP` to `MCPServer`.
- The SDK ships about one minor release a month.

(`research/2026-10-27_design-gaps-mcp.md` §2.)

**What's needed:**
- Revise DEC-005 with an ADR. Use a plain tool pattern that every client supports, and adopt Tasks later when the SDK supports it:
  - `start_run` returns a job id.
  - `get_run_status` / `get_run_result` let the agent poll.
  - Progress notifications report on the way.
- Pin `mcp>=2.3,<3`, commit `uv.lock`, and treat each SDK upgrade as its own reviewed PR.
- Re-check the reference designs (the MCP patterns this design first assumed) against the v2, stateless SDK before step 5. Patterns written against SDK v1 may not carry over.

**Existing assets to reuse:** `.claude/skills/mcp-builder/reference/python_mcp_server.md` (check it against SDK v2 naming before trusting it).

**Effort estimate:** 1 ADR plus a change to the step-5 contracts. Small, but it must land before the Evidence and tool contracts are frozen.

---

### GAP-03: Launch scope is too large for the timeline and for a reviewer who doesn't read code

**Severity:** CRITICAL. With no code today and launch in mid-December to January (DEC-019), three flagships on three runtimes with 1–2 months of dogfooding can't all meet the go-public gate. The gate requires that "each flagship [is] used on at least one real engagement".

**Current state:**
- DEC-004 plans 3 flagships: bank (R in Docker, PACTA then TRISK), PPA (hosted REopt API plus PySAM), and grid (federated PowerMCP).
- The game plan has 8 design steps before any code.
- DEC-019 targets launch about 7–13 weeks from today.
- DEC-020's review bottleneck caps throughput at about 3 workers, each limited to ~400-line PRs.

**Why it matters:** For a non-engineer, every runtime is its own source of setup bugs:
- Docker plus R image licensing (GAP-06).
- An external API whose domain just changed (GAP-05).
- A third-party MCP that lacks the needed tool (GAP-04).

The DEC-002 measure of success is cited demos, not three of them on day one. A single polished flagship beats three fragile ones at an event.

**What's needed:**
- Decide a **launch flagship** (recommended: PPA = PySAM plus REopt, which follows the PySAM thin slice that DEC-018 already puts first).
- Mark the bank and grid flagships as `alpha` / "coming in v0.2" at launch, or move the launch date.
- Change the go-public gate to "the launch flagship used on a real engagement".
- Tie this to Q-005 (the event date) and plan backwards from it.

**Existing assets to reuse:** DEC-018 thin-slice ordering; the go-public gate list; Q-005.

**Effort estimate:** A decision plus edits to DEC-004, DEC-019 and the game plan. Zero code.

---

### GAP-04: PowerMCP has no hosting-capacity tool (Q-004 already answered "no")

**Severity:** HIGH. The grid flagship as designed in DEC-006 can't be built by federation alone.

**Current state:** DEC-006 federates PowerMCP's OpenDSS server and rules out porting an earlier grid prototype. Q-004 plans a spike to check whether hosting capacity is possible.

**Why it matters:** PowerMCP is healthy:
- MIT licence, Harvard-led.
- Release 0.4.1 on 2026-10-19, commits on 2026-10-22, already on `mcp>=2,<3`.

But its OpenDSS server has about 50 fine-grained tools, only single snapshot solves, and **no hosting-capacity tool**. A hosting-capacity workflow composed of many tool calls would be slow, fragile and hard to put in an Evidence record. (`research/2026-10-27_design-gaps-mcp.md` §3.)

**What's needed:**
- Take Q-004's documented fallback now: a gta-owned OpenDSS hosting-capacity adapter (fresh code, IEEE test feeders only).
- Federate only an **allowlisted subset** of PowerMCP tools, with their `tools/list` output hash-pinned (see GAP-08).
- Revise DEC-006 with an ADR.

**Existing assets to reuse:** Q-004's own fallback text.

**Effort estimate:** 1 ADR now; 1 adapter plan (3–4 phases) in v0.1 or v0.2, depending on GAP-03.

---

### GAP-05: NREL is now NLR. The API domain, package name and key variable all changed

**Severity:** HIGH. Anything written against the old names fails outright, and the plan names NREL throughout.

**Current state:** DEC-011, Q-003, ASM-002, `README.md` and the game plan all say "NREL REopt API" and "PySAM".

**Why it matters:**
- NREL was renamed the National Laboratory of the Rockies (NLR) on 2025-12-01.
- `developer.nrel.gov` stopped resolving on 2026-05-29 and does not redirect. The new base URL is `developer.nlr.gov`, and existing keys still work.
- REopt.jl now reads `NLR_DEVELOPER_API_KEY`.
- PySAM is now published as `NLR-PySAM` (8.0.0).
- Only REopt API v3 (`/api/reopt/stable`) is live. Keys get 1,000 requests/hour; `DEMO_KEY` gets 30/hour and 50/day.
- The terms of use bar endorsement claims and require users to indemnify DOE/NLR.
- REopt® is a registered mark, and its licence bars that name on modified versions.
- Layoffs in 2025–26 point to funding risk, but no deprecation has been announced.

(`research/2026-10-27_design-gaps-legal.md` §4, `research/2026-10-27_design-gaps-mcp.md` §4.)

**What's needed:**
- Update the brainstorm, README and game plan to NLR naming.
- Record the base URL, API version, rate limits and terms in `adapters/reopt-api/adapter.yaml`.
- Name the adapter descriptively ("REopt API adapter") and add a no-endorsement line.
- Add Q-003's fallback (local REopt.jl in Docker) as an explicit contingency in case the hosted API is defunded.

**Existing assets to reuse:** Q-003 spike plan; DEC-015 nightly live E2E, which will catch future drift.

**Effort estimate:** A docs edit now; the facts flow into the step-5 `adapter.yaml`.

---

### GAP-06: Licence and data-rights obligations go beyond "record the licence"

**Severity:** HIGH. A public Docker image and committed fixtures each create obligations, and one wrong scenario file in history forces the "squash to a fresh repo" fallback.

**Current state:** Q-002 says to verify licences and "record them in each adapter.yaml". DEC-007 says synthetic data only. CON-001 covers client names but not third-party data licences.

**Why it matters:**

Licences:
- trisk.model is **GPL-3.0**. Its DESCRIPTION file says LGPL, which conflicts, and R itself is GPL.
- A public Docker image bundling them must meet GPL source-offer and notice obligations. The MIT hub is fine as long as it calls TRISK as a separate process.
- TRISK has one active maintainer, no releases and no Docker image.
- r2dii and pacta.loanbook are MIT, r2dii.data is CC0, PowerMCP is MIT, and PySAM/SSC is BSD-3 (it bundles LGPL NLopt and lp_solve). REopt.jl is Apache-2.0.

Data:
- PACTA's real input (ABCD from Asset Impact/GRESB) is commercial.
- IEA WEO/NZE scenario data can't be committed.
- NGFS bars redistributing "substantial" parts.
- JRC GECO is reusable with attribution.
- TRISK's scenario file and PACTA's prepared scenario CSVs state no licence.
- r2dii.data's demo sets are synthetic and CC0, so they are the safe fixtures.

(`research/2026-10-27_design-gaps-legal.md` §1–3.)

**What's needed:**
- Add a **data-rights rule** next to CON-001: "Only CC0/CC-BY/public-domain data, with its licence recorded per fixture." Extend the denylist or a CI check to block known scenario files.
- Add a `THIRD_PARTY_NOTICES` file and a GPL source-offer note for the R image.
- Record TRISK's bus factor (one maintainer) as a flagship risk.
- Build bank fixtures only from r2dii.data demo sets or self-generated synthetic data.

**Existing assets to reuse:** CON-001 denylist mechanism; the `adapter.yaml` licence field from Q-002; a synthetic bank book generated from scratch.

**Effort estimate:** 1 ADR (data-rights policy), 1 notices file, 1 CI check. Small, but it must exist before the first fixture PR.

---

### GAP-07: Human accountability when no human reads the code

**Severity:** HIGH. This is the gap most specific to you. Several current practices certify things in your name that nobody has checked by hand.

**Current state:**
- AGENTS.md tells Codex workers to `git commit -s`, which signs the Developer Certificate of Origin (DCO) in your name.
- Orchestrator commits carry `Co-Authored-By: Claude`.
- No public statement says the code is AI-written.
- Review is entirely agent-run (`/simplify`, `/code-review`), and DEC-017 has you merge based on plain-language summaries.

**Why it matters:**
- The Linux kernel rule is that AI agents **must not** add `Signed-off-by`; only a human certifies the DCO, and the AI gets `Assisted-by:`. OpenInfra says not to use `Co-Authored-By:` for AI.
- The US Copyright Office says prompts alone don't make you the author, so the copyright position of agent-written code is weaker. MIT still works as a permission, but mention the position honestly.
- AI policies at Ghostty, curl, Fedora, BeeWare and JOSS converge on disclosure plus a human who stays accountable.
- On a credibility project, being caught out ("the AI-written climate tool") costs more than disclosing up front.

(`research/2026-10-27_design-gaps-legal.md` §7, `research/2026-10-27_design-gaps-oss.md` §1.)

**What's needed:**
- Workers commit **without** `-s`, using `Assisted-by: codex/<model>`. You add the human sign-off when you merge: the squash commit carries your `Signed-off-by`.
- Publish an `AI_POLICY.md` that covers:
  - how gta itself is built;
  - that the maintainer is accountable;
  - the rules for outside contributors (disclose AI help, no autonomous-agent PRs, no AI-written replies to maintainers).
- Add a **human technical reviewer** to the go-public gate: one trusted engineer who reviews `hub/`, `spec/` and the Evidence schema once before launch, and again at each minor release. Agent review can't catch an agent's blind spots.
- Add a short "Limitations and intended use" note: outputs are model estimates, not investment, financial or engineering advice; validate before deciding. No standard wording exists in climate or energy OSS, so write your own (`research/2026-10-27_design-gaps-oss.md` §9).
- Use `/verify` (installed) on milestone claims so "done" is checked by evidence, not by summary.

**Existing assets to reuse:** DEC-020 `Assisted-by:` trailer and Q-010 log; the `verify` skill; the PR template planned in DEC-017.

**Effort estimate:** Edit AGENTS.md and DEC-017/020, write 2 short docs, recruit 1 human reviewer.

---

### GAP-08: No threat model for a local hub that runs engines and proxies someone else's MCP

**Severity:** HIGH. MCP tooling had dozens of CVEs in 2025–26, and a hub that holds an API key, runs Docker and relays a third-party server's text into an agent is exactly the pattern being exploited.

**Current state:** Only `SECURITY.md` (for reporting) is planned. DEC-006 says the hub "must register/proxy external MCP servers". DEC-014 renders HTML reports from engine output.

**Why it matters:** The official MCP security guidance and the OWASP MCP Top 10 call for the controls below. Real incidents include the MCP Inspector and `mcp-remote` CVEs, Filesystem-server symlink and prefix-escape bugs, and an April 2026 stdio command-execution issue. (`research/2026-10-27_design-gaps-mcp.md` §1.)
- Hash-pin proxied tool descriptions to catch "rug pulls".
- Rewrite proxied descriptions rather than passing them through.
- Treat proxied output as data, never as instructions.
- Never forward tokens.
- Resolve real paths before checking that they sit inside allowed folders, and reject symlinks.
- Never build shell strings from LLM input.
- Use random job handles.

**What's needed:**
- Write a one-page `docs/security/threat-model.md` at step 5, covering assets, trust boundaries (client to hub, hub to engine CLI, hub to Docker, hub to PowerMCP, engine output to the HTML report) and one control per boundary.
- Make the controls conformance tests (DEC-010): path-escape, argv-injection and HTML-escaping cases.
- This also covers the "security self-assessment" item in OSPS Baseline Level 2.

**Existing assets to reuse:** the DEC-010 conformance suite; `code-modernization:security-auditor` agent for the step-6 review.

**Effort estimate:** 1 doc plus about 6 conformance cases; it folds into step 5 and step 6.

---

### GAP-09: The plan has no citation infrastructure, though being cited is the goal

**Severity:** HIGH. DEC-002 defines success as citation, and Zenodo only mints DOIs for releases made *after* it is switched on.

**Current state:** Nothing in the repo or game plan mentions CITATION.cff, a DOI or archiving.

**Why it matters:**
- Zenodo's GitHub integration mints a DOI for each release, plus a "concept DOI" that always points to the latest version.
- `CITATION.cff` adds GitHub's "Cite this repository" button.
- Software Heritage gives permanent identifiers for exact versions.
- JOSS needs more than 6 months of public, active history and rejects thin API wrappers, so mid-2027 at the earliest. pyOpenSci is broader.
- Proposals and slides can then cite a version DOI that matches the pinned release tag DEC-017 already requires.

(`research/2026-10-27_design-gaps-oss.md` §3.)

**What's needed:**
- Add `CITATION.cff` and `.zenodo.json` to the step-0 community files.
- Switch on Zenodo the day of the flip, before the first public release.
- Save to Software Heritage at launch.
- Put JOSS or pyOpenSci on the 2027 roadmap.

**Existing assets to reuse:** release-please and pinned tags (DEC-017); DEC-014 demo pinning.

**Effort estimate:** 2 small files plus 2 checklist items.

---

### GAP-10: The private phase has fewer protections than the plan implies, and limited CI minutes

**Severity:** HIGH. Until the flip, the denylist and gitleaks are your only real defences against a secret or client name entering history, and neither exists yet.

**Current state:**
- Q-009 already notes branch protection is unavailable on Free private repos.
- The game plan's "Hygiene" box lists "secret scanning + push protection" without saying it only works once public.
- `activeContext.md` lists the denylist pre-commit hook and CI as not done.

**Why it matters:**
- On GitHub Free, rulesets and branch protection work only on public repos.
- Push protection and secret scanning on private org repos need paid Secret Protection (about $19 per committer per month).
- Private repos get 2,000 Actions minutes a month, and macOS minutes cost about 10x Linux. Docker R builds plus nightly E2E can eat that quickly.

(`research/2026-10-27_design-gaps-oss.md` §0, §5.)

**What's needed:**
- Make the local pre-commit hooks (gitleaks plus the denylist) the **first** step-0 deliverable, before any further commits.
- Label the push-protection and Scorecard items "on at flip".
- Keep CI Linux-only while private, and run nightly E2E weekly until the flip.
- Write a "flip-day runbook" with every switch in order: rulesets, push protection, private vulnerability reporting, Scorecard, Zenodo, traffic snapshot (GAP-13).

**Existing assets to reuse:** Q-009 reasoning; DEC-019 launch list; CON-001.

**Effort estimate:** 1 small hooks PR plus a 1-page runbook.

---

### GAP-11: You haven't decided how event audiences will install it, or what the package is called

**Severity:** HIGH. Bankers and corporate buyers at CEBA, GEAPP or PCAF won't install uv, Docker and an MCP config by hand, and the name affects both discoverability and trademark risk.

**Current state:** ASM-001 says "CLI `gta`, `uv`/`uvx` install". There is no distribution decision, no PyPI name reservation and no MCP Registry entry.

**Why it matters:**
- PyPI `gta` and `green-transition-anything` are free today.
- Take-Two holds "GTA" marks that cover software, so a fuller distribution name lowers risk and helps search (`gta` returns Grand Theft Auto).
- The official MCP Registry is in preview, holds metadata only, and checks ownership through an `mcp-name:` line in the README.
- `.mcpb` bundles give a one-click install in Claude Desktop, the friendliest route for non-developers.
- The `pypa/gh-action-pypi-publish` action with Trusted Publishing creates Sigstore attestations by default; `uv publish` does not.

(`research/2026-10-27_design-gaps-legal.md` §4, `research/2026-10-27_design-gaps-oss.md` §4.)

**What's needed:**
- An ADR for the distribution name (recommended: `green-transition-anything` on PyPI, keeping `gta` as the CLI command).
- Reserve the name with a placeholder release only when ready, using Trusted Publishing.
- Choose the MCP Registry namespace (`io.github.tukucorp/...`).
- Add an `.mcpb` bundle to the launch flagship's deliverables.
- Add "install from the README on a clean machine" to the gate, already partly covered by the colleague test.

**Existing assets to reuse:** `mcp-server-dev:build-mcpb` skill (installed); DEC-019 colleague test.

**Effort estimate:** 1 ADR; packaging becomes 1 plan (2 phases) after the thin slice.

---

## Second-Tier Gaps

| Gap | Severity | Summary | Existing Assets |
|---|---|---|---|
| GAP-12 Evidence schema uses a bespoke vocabulary and has no versioning | MEDIUM | Name the Evidence fields after W3C PROV terms and export a Workflow Run RO-Crate next to each report, so outside reviewers recognise the provenance format. Version `adapter.yaml` and Evidence separately from the package (a `$id` plus a schema version) and write a deprecation rule (SemVer 0.x lets "anything change"). Sources: `research/2026-10-27_design-gaps-mcp.md` §5, `research/2026-10-27_design-gaps-oss.md` §8. | DEC-013 field list |
| GAP-13 No launch or measurement plan | MEDIUM | GitHub keeps traffic data for only 14 days, so add a daily snapshot Action from the flip. Track CHAOSS starter metrics, PyPI downloads, DOI resolutions and citations. Pick channels (openmod list and forum, LF Energy, OS-Climate, LinkedIn; Show HN only once, with a runnable demo). Check event CFP deadlines, which often close months before the event (Q-005). Source: `research/2026-10-27_design-gaps-oss.md` §7. | DEC-002, DEC-014 recordings, Q-005 |
| GAP-14 No support, governance or succession files | MEDIUM | Add `SUPPORT.md` (best effort, no SLA, where to ask) and a short `GOVERNANCE.md` (maintainer list and roles, how decisions are made, who takes over or archives if you stop). Set PRs to "Collaborators only" at launch, so outsiders propose via issues, which fits issue-first and protects your review time. Meet OSPS Baseline Level 1 and track Level 2. Source: `research/2026-10-27_design-gaps-oss.md` §1–2. | DEC-017 community files, TukuCorp org (a backup owner can be added) |
| GAP-15 Golden-test tolerance rules undefined | MEDIUM | Numbers differ slightly across OS and BLAS, and MILP solvers are nondeterministic. Use pytest-regressions with per-field tolerances, compare REopt objectives within the solver gap, and keep hosted-API goldens as nightly drift checks, not merge gates. Source: `research/2026-10-27_design-gaps-mcp.md` §6. | DEC-015 already splits PR goldens from nightly live E2E |
| GAP-16 No contact with target users before the PRD | MEDIUM | Step 4 writes the PRD without talking to 3–5 real target users (a bank risk analyst, a corporate energy buyer, a utility planner). A 30-minute call each would confirm which flagship output they would cite. | Q-005; CEBA/GEAPP/PCAF contacts; `brainstorm` skill |
| GAP-17 Docs tooling choice | LOW | MkDocs Material reaches end of life on 2026-11-05. If a docs site is added, use Zensical or Sphinx and the Diátaxis split (tutorial, how-to, reference, explanation). The README alone is fine for v0.1. Source: `research/2026-10-27_design-gaps-oss.md` §6. | `README.md` |
| GAP-18 Unclear tool-usability testing | LOW | Test that an agent actually picks the right tool from the descriptions (MCP Inspector, the mcp-builder evaluation harness) and keep the tool count small to avoid context bloat. Source: `research/2026-10-27_design-gaps-mcp.md` §7. | `.claude/skills/mcp-builder/scripts/evaluation.py` |
| GAP-19 Worker dry run not done | LOW | `activeContext.md` notes the `codex exec` command has never been run end to end. Do it on the first low-risk issue (the pre-commit hooks PR is a good candidate). | `docs/agents/*`, CLAUDE.md steps 1–7 |

---

## Recommended Sprint Sequencing

Mapped onto the existing game-plan steps, so nothing new needs to be invented.

| Priority | Gap | Rationale |
|---|---|---|
| Now (this week, no code) | GAP-01 consent email | Longest calendar lead time; blocks the flip. |
| Now | GAP-03 launch-flagship decision (+ Q-005 event date) | Every later step's size depends on it. |
| Step 0 | GAP-10 pre-commit hooks (gitleaks + denylist) as first PR; GAP-19 worker dry run on it | Protects history before anything else lands; tests DEC-020 cheaply. |
| Step 0 | GAP-07 AGENTS.md DCO change + `AI_POLICY.md`; GAP-09 `CITATION.cff`; GAP-14 `SUPPORT.md`/`GOVERNANCE.md` | All belong with the community files already planned. |
| Step 1 (research) | GAP-05 NLR update; GAP-04 take Q-004 fallback; GAP-06 licence/data audit | Q-002, Q-003 and Q-004 are partly answered already; turn them into decisions. |
| Step 3 (ADRs) | ADRs for GAP-02 (no Tasks), GAP-04 (DEC-006), GAP-06 (data rights), GAP-11 (name/distribution), GAP-01 (ownership) | ADRs are the planned home for exactly these revisions. |
| Step 4 (PRD) | GAP-16 user calls; GAP-07 limitations note | Inputs to the "what & why". |
| Step 5 (contracts) | GAP-02 job-handle tools; GAP-12 PROV naming and schema versioning; GAP-08 threat model; GAP-15 tolerance rules | All shape the schemas before they freeze. |
| Step 6 (review) | GAP-08 security-auditor pass; GAP-07 human technical reviewer's first look | Independent eyes before `/plan`. |
| Flip day | GAP-10 runbook; GAP-09 Zenodo + Software Heritage; GAP-13 traffic snapshot; GAP-11 registry + PyPI | One ordered checklist. |
| 2027 | JOSS / pyOpenSci (GAP-09), docs site (GAP-17), tool evals (GAP-18) | Need public history or real users first. |

---

## Risk Register

| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Employer claims the code, or objects to the name in the README | Takedown after launch; reputational damage at the very events the project targets | M | GAP-01 written consent before the flip |
| Hosted REopt API defunded or changed again | PPA flagship demo breaks | M | Nightly E2E (DEC-015), documented Q-003 fallback to local REopt.jl (GAP-05) |
| A licensed scenario file or secret lands in history | Fresh-repo squash at launch; history-as-credibility lost | M | GAP-06 data-rights CI check, GAP-10 hooks first |
| MCP SDK breaking change mid-build | Rework of the hub | H | GAP-02 pin `<3`, upgrade-only PRs, no Tasks dependency |
| Agent-only review misses a design flaw | Wrong numbers in a cited demo | M | GAP-07 human technical reviewer, golden tests, `/verify` |
| TRISK upstream stalls (1 maintainer) | Bank flagship stuck on an old version | M | Pin a commit, record the risk, keep the bank flagship in v0.2 (GAP-03) |
| Proxied PowerMCP tool changes silently | Hub relays changed or malicious instructions | L–M | GAP-08 allowlist + hash-pinned `tools/list` |
| Launch slips past the event | Missed thought-leadership window | H | GAP-03 single launch flagship, plan back from Q-005 |
| Low-quality outside PRs flood the repo after launch | Your review time is consumed | M | GAP-14 "Collaborators only" PRs + `AI_POLICY.md` |

---

## Suggested Next Step

1. Answer the two "now" items yourself: send the consent email (GAP-01), and pick the launch flagship and event date (GAP-03, Q-005).
2. Then have the orchestrator fold the accepted gaps into the brainstorm (revise DEC-004/005/006/011, add the new questions) and update `docs/game-plan.html` together with its published artifact.
3. Run `/plan` for the step-0 bundle: hooks, community files, AI policy and citation files.
