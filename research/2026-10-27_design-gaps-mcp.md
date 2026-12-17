# gta pre-planning research: MCP security, spec status, upstream health, provenance, testing, evals

Researched 2026-10-27, web only. Every claim has a URL. **[unverified]** means it comes from a secondary source or a search snippet I did not confirm against the primary page. **[verified]** means I fetched and read the primary page today.

---

## 0. Decision-relevant headlines

1. **The official Python SDK has no Tasks support today.** `mcp` 2.x (2.0.0 shipped 2026-07-28, latest 2.3.0 on 2 Oct) *removed* the 2025-11-25 experimental Tasks API, and v2.2.0 lists the new Tasks extension (SEP-2663) as a known gap. The only Python implementation found is `fastmcp-tasks`, which belongs to the separate FastMCP project. [verified: https://github.com/modelcontextprotocol/python-sdk/releases , https://py.sdk.modelcontextprotocol.io/v2/migration/]
2. **The spec moved a lot this year.** The 2026-07-28 spec is stateless: no `initialize` and no session ID. Tasks became an extension, and Sampling, Roots and Logging are deprecated with a 12-month minimum window. The spec now tells servers to "mint an explicit handle from a tool", which is a ready-made pattern for long jobs. [verified: https://blog.modelcontextprotocol.io/posts/2026-07-28/]
3. **PowerMCP is alive but alpha.** It has an MIT licence, 0.4.1 released 2026-10-19, commits as recent as 2026-10-22, and is Harvard-led. It already depends on `mcp>=2,<3`. Its OpenDSS server exposes about 50 fine-grained tools, has **no hosting-capacity tool**, and supports snapshot solves only. [verified: https://github.com/Power-Agent/PowerMCP , https://pypi.org/project/powermcp/ , https://github.com/Power-Agent/PowerMCP/tree/main/OpenDSS]
4. **Upstream renames already break URLs.** NREL is now the National Laboratory of the Rockies (NLR). `developer.nrel.gov` stopped resolving on 2026-05-29, with no redirect, so use `developer.nlr.gov`. PySAM now publishes on PyPI as `NLR-PySAM`. [verified: https://developer.nlr.gov/docs/nlr-domain-transition , https://pypi.org/project/NLR-PySAM/]
5. **TRISK has a bus factor of 1 and a GPL-3.0 licence.** All 10 recent commits come from one author. PACTA `r2dii.analysis` is stable but slow: its last commit was 2026-01-12. [verified: https://github.com/Theia-Finance-Labs/trisk.model/commits/main , https://github.com/RMI-PACTA/r2dii.analysis/commits/main]

---

## 1. MCP security best practice and threat model

### 1.1 Official MCP Security Best Practices (spec `latest` = 2026-07-28) [verified]
Source: https://modelcontextprotocol.io/specification/latest/basic/security_best_practices
- **Confused deputy.** This applies to MCP proxy servers that use a static OAuth client ID with a third party. They **MUST** implement per-client consent before forwarding, use exact `redirect_uri` matching, and use single-use `state` values that are set only after consent.
- **Token passthrough.** It is forbidden: "MCP servers **MUST NOT** accept any tokens that were not explicitly issued for the MCP server." This matters for gta because the REopt key must be held by the adapter and never forwarded from client-supplied credentials.
- **SSRF.** This covers OAuth metadata discovery: block private ranges and 169.254.169.254, enforce HTTPS, and watch for DNS-rebinding TOCTOU.
- **State handle hijacking** is new with stateless MCP. Possession of a handle is not authentication. Use random, expiring handles bound to the principal (`<user_id>:<handle>`). This applies directly to job and task IDs.
- **Local MCP server compromise.** Malicious startup commands, malicious payloads and DNS rebinding against localhost HTTP servers are the named attacks. Servers meant to run locally **SHOULD** use stdio, or HTTP with an auth token or a unix socket.
- **stdio transport in proxy scenarios.** A proxy that spawns child stdio servers is an escalation path from XSS to RCE. The page recommends sandboxing spawned processes, restricting their filesystem access, logging all stdio usage and requiring authorisation for dangerous commands. **This describes gta's hub-proxies-PowerMCP topology.**
- Other sections cover OAuth URL scheme validation (never open URLs via a shell), mix-up attacks (RFC 9207 `iss`), localhost redirect impersonation, CIMD trust and scope minimisation.

### 1.2 OWASP lists
- **OWASP MCP Top 10** (each entry suffixed ":2025"; project in "Phase 3: Beta Release and Pilot Testing"). [verified: https://owasp.org/www-project-mcp-top-10/]
  - MCP01 Token Mismanagement & Secret Exposure
  - MCP02 Privilege Escalation via Scope Creep
  - MCP03 Tool Poisoning
  - MCP04 Software Supply Chain Attacks & Dependency Tampering
  - MCP05 Command Injection & Execution
  - MCP06 Prompt Injection via Contextual Payloads
  - MCP07 Insufficient AuthN/AuthZ
  - MCP08 Lack of Audit and Telemetry
  - MCP09 Shadow MCP Servers
  - MCP10 Context Injection & Over-Sharing
- **OWASP Top 10 for Agentic Applications 2026** (ASI01–ASI10, released 2025-12-09; ASI01 = Agent Goal Hijack). [unverified, secondary: https://www.giskard.ai/knowledge/owasp-top-10-for-agentic-application-2026 , https://cycode.com/blog/owasp-top-10-agentic-applications/]
- **NSA AISC Cybersecurity Information Sheet**, "MCP: Security Design Considerations for AI-Driven Automation", published 2026-05-20. It flags context poisoning, where one system's output is treated as instructions by another. [partly verified, PDF not fully read: https://www.nsa.gov/Portals/75/documents/Cybersecurity/CSI_MCP_SECURITY.pdf ; summary: https://www.reedsmith.com/our-insights/blogs/viewpoints/102mvg9/nsa-publishes-security-guidance-on-designing-ai-systems-with-model-context-protoc/]

### 1.3 Tool poisoning, prompt injection via outputs, rug pulls
- **Tool poisoning** (Invariant Labs, April 2025): hidden instructions in a tool description tell the agent to read `~/.ssh/id_rsa` and similar files. **Tool shadowing:** one server's description changes how the model uses another server's tools. [unverified, secondary: https://glasp.ai/articles/mcp-security-tool-poisoning-supply-chain , https://dev.to/waxell/the-mcp-rug-pull-attack-the-threat-that-changes-your-tools-after-youve-approved-them-2km0]
- **Rug pull:** a server changes tool descriptions or behaviour after approval, and clients re-load without asking the user again. The usual mitigation is to hash-pin `tools/list` output. `mcp-scan` (Invariant Labs, reportedly acquired by Snyk in June 2025) does "tool pinning" by hashing descriptions. [Invariant blog: https://invariantlabs.ai/blog/introducing-mcp-scan ; Snyk acquisition unverified: https://appsecsanta.com/mcp-scan]
- **postmark-mcp** (September 2025): a malicious npm "Postmark MCP" package silently BCC'd every email to an attacker. It is the canonical rug-pull and supply-chain incident. [unverified, secondary: https://dev.to/waxell/the-mcp-rug-pull-attack-the-threat-that-changes-your-tools-after-youve-approved-them-2km0]
- The CSA research note (2026-07) says MCP has no native mechanism to detect injections in tool descriptions or outputs. [unverified: https://labs.cloudsecurityalliance.org/research-rb/csa-whitepaper-mcp-security-tool-poisoning-20260506-csa-styl/]

### 1.4 Notable CVEs and incidents
| ID | What | Source |
|---|---|---|
| CVE-2025-49596 | MCP Inspector <0.14.1: no auth between the browser UI and the proxy, so a website can reach the local proxy and spawn stdio commands (CVSS 9.4) | https://nvd.nist.gov/vuln/detail/CVE-2025-49596 [snippet] |
| CVE-2025-6514 | `mcp-remote` 0.0.5–0.1.15: OS command injection from a malicious server via the OAuth `authorization_endpoint` (CVSS 9.6); fixed in 0.1.16 | https://cybersecuritynews.com/critical-mcp-remote-vulnerability-exposes-llm-clients/amp/ [unverified] |
| CVE-2025-53109 / -53110 | Anthropic Filesystem MCP server ("EscapeRoute", Cymulate): symlink not resolved before the allow-root check, and string-prefix root matching; fixed in 0.6.4 / 2025.7.01 | https://www.zealynx.io/blogs/escaperoute-anthropic-filesystem-mcp , https://www.sentinelone.com/vulnerability-database/cve-2025-53109/ [unverified] |
| CVE-2025-68143 | `mcp-server-git` `git_init` accepts arbitrary paths (CWE-22); tool removed in 2025.9.25 | https://www.incibe.es/en/incibe-cert/early-warning/vulnerabilities/cve-2025-68143 [unverified] |
| OX Security, April 2026 | "By-design" stdio command execution: the official SDKs run the configured `command` with no validation, so downstream projects inherit RCE; more than 10 downstream CVEs (e.g. CVE-2026-26029 sf-mcp-server, CVE-2026-22688 WeKnora). Sources disagree on what CVE-2026-30623 is attached to | https://labs.cloudsecurityalliance.org/research/csa-research-note-mcp-sdk-rce-by-design-20260422-csa-styled/ , https://dev.to/gentic_news/mcps-cve-2026-30623-anthropic-wont-fix-stdio-command-injection-mh6 [unverified] |
| Jan–Feb 2026 | More than 30 CVEs filed against MCP servers, clients and infrastructure | https://mcp.directory/blog/mcp-security-200000-exposed-servers-owasp-mcp-top-10-cves [unverified] |

Lesson for path handling: application-level prefix checks are not a sandbox. Use `Path.resolve()` (realpath) and then `is_relative_to()`, or kernel isolation (containers, `openat2` with `RESOLVE_BENEATH`). PowerMCP's own README admits a TOCTOU gap in its `POWERIO_MCP_ALLOWED_ROOTS` path policy. [verified: https://github.com/Power-Agent/PowerMCP]

### 1.5 What a gta threat model should cover (synthesis)
Assets to protect: the user's REopt/NLR API key; local files (client configs in `gta-work`); the host (Docker daemon access for R containers); the integrity of the Evidence record and of report numbers.

Trust boundaries and threats:
1. **MCP client to the gta hub (stdio).** Tool-argument injection into CLI adapters (argv built from LLM-supplied strings; never `shell=True`). Path traversal in any file-path argument, solved with realpath plus an allow-root check plus symlink rejection. Over-broad tools.
2. **gta hub to PowerMCP (proxied, child stdio process).**
   - Rug pull: pin the PowerMCP version and wheel hash (`uv.lock`), and also hash-pin its `tools/list` (names, descriptions, schemas). Refuse to start, or require re-approval, on any diff.
   - Tool poisoning or shadowing: re-publish only an allowlisted subset of PowerMCP tools under gta-authored descriptions instead of passing descriptions through.
   - Prompt injection in outputs: treat proxied results as data. Wrap them in typed fields, cap their size, and never feed them into a tool description.
   - Process isolation: spawn with a minimal env (no REopt key), a working directory restricted to a scratch dir, and `POWERIO_MCP_ALLOWED_ROOTS` set.
   - Supply chain: PowerMCP's own deps (e.g. `pandapower` unpinned in its pyproject: https://raw.githubusercontent.com/Power-Agent/PowerMCP/main/pyproject.toml).
3. **gta to the REopt hosted API.** Key in env or OS keyring, never in tool args, logs or Evidence `raw`. No token passthrough. Fixed base URL (`developer.nlr.gov`) to rule out SSRF. Rate limits. Outbound data disclosure: REopt inputs leave the machine, so they must be synthetic in the public repo.
4. **gta to Docker (PACTA/TRISK).** Pin images by digest. Run without `--privileged`. Read-only mount of inputs, a single writable output mount, `--network none` where possible.
5. **Outputs to offline HTML reports.** Escape all engine strings (stored XSS in a report opened in a browser). No remote JS (offline). Content from proxied tools can be adversarial.
6. **Task and job handles.** Random, expiring handles bound to the principal (spec §State Handle Hijacking).
7. **Audit (OWASP MCP08).** The Evidence lineage doubles as an audit log, so record which proxied tool and version produced each value.
8. **Dev tooling.** MCP Inspector ≥0.14.1, and never leave an HTTP transport listening without auth.

---

## 2. MCP spec status and SDK churn

### 2.1 Spec versions
- **Current: `2026-07-28`** (RC locked 2026-05-21, final 2026-07-28; replaces 2025-11-25). [verified: https://blog.modelcontextprotocol.io/posts/2026-07-28/]
  - Stateless core. `initialize`/`initialized` and `Mcp-Session-Id` are retired. Each request carries its version, client identity and capabilities in `_meta`. There is an optional `server/discover` call.
  - Multi Round-Trip Requests (MRTR) replace server-initiated sampling, elicitation and roots requests.
  - Streamable HTTP requests must carry `Mcp-Method` and `Mcp-Name` headers. The legacy HTTP+SSE transport is deprecated, with a year-long off-ramp.
  - A formal **extensions framework** exists: Tasks, MCP Apps, and Enterprise Managed Authorization.
  - Roots, Sampling and Logging are deprecated, with at least 12 months of support. DCR is deprecated in favour of CIMD. There is a formal 12-month minimum deprecation policy.
  - Tier-1 SDKs supporting 2026-07-28 on day one: TypeScript, Python, Go, C#. Rust is in beta.
- Previous versions: 2025-11-25 (introduced experimental Tasks, SEP-1686), 2025-06-18, 2025-03-26, 2024-11-05. [https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices shows the version tree]

### 2.2 Tasks
- **SEP-2663 Tasks Extension, status Final, Extensions Track**, identifier `io.modelcontextprotocol/tasks`. [verified: https://tasks.extensions.modelcontextprotocol.io/seps/2663-tasks-extension]
  - Methods: `tasks/get` (poll), `tasks/update` (deliver `inputResponses`), `tasks/cancel` (cooperative), and `notifications/tasks` via `subscriptions/listen`.
  - Only `tools/call` can be task-augmented. The server decides per request whether to return a `CreateTaskResult` (`resultType: "task"`), and it must not return one unless the client declared the extension on that request (error `-32021` otherwise).
  - Changes from 2025-11-25 experimental Tasks: `tasks/result`, `tasks/list`, the `task` param on `tools/call` and client-hosted tasks are all removed. `failed` now means JSON-RPC errors only, so a tool result with `isError` reports as `completed`.
  - The extension is "intended to be promoted into the core protocol" once it is stable and widely adopted, so it is not core today.
- **Python SDK:** "Tasks (SEP-1686) were removed from the MCP specification and are no longer part of this SDK… The SDK does not implement this extension yet." Detached work has no v2 equivalent until it does, so use progress reporting. [verified: https://py.sdk.modelcontextprotocol.io/v2/migration/]
- **FastMCP `fastmcp-tasks`** 4.0.x (September 2026) implements SEP-2663 server-side on FastMCP's Docket engine. It is reportedly the only Python implementation, and field details "may still change". [unverified: https://simple-repository.app.cern.ch/project/fastmcp-tasks , https://gofastmcp.com/development/v4-notes/background-tasks]
- The C# SDK ships `ModelContextProtocol.Extensions.Tasks`. [unverified: https://csharp.sdk.modelcontextprotocol.io/v2/concepts/tasks/tasks.html]
- **What this means for gta:** with the official Python SDK, long-running jobs today mean either (a) an explicit job-handle pattern (`*_start` returns a handle, then `*_status`/`*_result`), which the spec itself endorses for state, plus progress notifications, or (b) a dependency on `fastmcp-tasks`/FastMCP, which conflicts with "official MCP Python SDK" and would need an ADR. Client support for the Tasks extension is also unverified, so (a) works with every client.

### 2.3 Python SDK cadence and pinning [verified: https://github.com/modelcontextprotocol/python-sdk/releases]
- v2.0.0rc1 on 27 Jul, then v2.0.0 on 28 Jul, v2.1.0 on 24 Aug, v2.1.1 on 25 Aug, v2.0.1 on 26 Aug, v2.2.0 on 7 Sep and v2.3.0 on 2 Oct (2026). That is roughly one minor release a month.
- v1.x is in maintenance mode, with "security fixes from now on" (v1.29.1 on 24 Aug, v1.30.0 on 7 Sep).
- v2 breaking changes [verified: https://py.sdk.modelcontextprotocol.io/v2/migration/]:
  - `FastMCP` becomes `MCPServer` (`mcp.server.mcpserver`); `McpError` becomes `MCPError`.
  - camelCase fields become snake_case (`by_alias=True` for wire output); types moved to a `mcp-types` package.
  - `httpx` is replaced by `httpx2`; `opentelemetry-api` is a hard dependency and OpenTelemetry is on by default.
  - `MCP_*` env and `.env` are no longer read; transport params move to `run()`; 4 MiB default request cap.
  - Tool exceptions no longer become `isError` in the low-level server; inbound traffic and results are schema-validated.
  - `create_connected_server_and_client_session` was removed (this affects tests); WebSocket transport was removed.
- Client `mode='auto'` probes `server/discover` and falls back to `initialize`, so a v2 client can talk to older servers. On 2026-07-28 connections, server-initiated sampling, elicitation and roots raise `NoBackChannelError`.
- **Pinning practice:** the SDK docs recommend a `<2` upper bound for those staying on v1. PowerMCP pins `mcp>=2,<3`. For gta, use `mcp>=2.3,<3` plus `uv.lock`, and treat each minor as a reviewed bump because 2.x minors still shift behaviour (unverified inference).

### 2.4 Official MCP Registry
- `registry.modelcontextprotocol.io` is still labelled **preview**, with its API frozen at v0.1 since October 2025. Namespaces are verified by GitHub auth (`io.github.<user>/…`) or DNS/HTTP proof (`com.example/…`). A verified namespace shows who filed the record, not that the endpoint is safe. [unverified, secondary: https://pub.towardsai.net/mcp-registries-in-mid-2026-one-upstream-won-2ce541b92036 , https://glama.ai/blog/2026-01-24-official-mcp-registry-serverjson-requirements , https://developertoolkit.ai/en/ecosystem/mcp/registry-and-gateways/]
- PowerMCP does not appear to publish to the registry (not checked).

### 2.5 How fast the ground is moving
Since November 2024 the spec has seen 5 revisions, one of which (2026-07-28) was a major breaking redesign. The SDK took a major bump in July 2026 with monthly minors since. Tasks went from experimental core to removed to extension within 8 months. The conformance suite's 2026-07-28 scenarios were alpha-only (0.2 alphas) as of July 2026. [unverified: https://qaskills.sh/blog/mcp-official-conformance-suite-server-guide-2026]

---

## 3. PowerMCP health and OpenDSS MCP alternatives

### 3.1 PowerMCP (github.com/Power-Agent/PowerMCP) [verified]
- **Licence:** MIT. **Stars/forks:** 230 / 67. **Commits:** 434. **Open:** 6 issues, 9 PRs. https://github.com/Power-Agent/PowerMCP
- **Maintainers:** Power-Agent org, Power and AI Initiative at Harvard SEAS (poweragent.seas.harvard.edu), 11 named core contributors. qian-harvard does most merges and releases and often co-commits with a `claude` account. https://github.com/Power-Agent/PowerMCP/commits/main
- **Activity:** active. Commits on 15, 16, 18, 19 and 22 October 2026, including subprocess-argument hardening (HOPE/Julia) and an OpenDSS 13-bus Linux fix (PR #136, 22 Oct). https://github.com/Power-Agent/PowerMCP/commits/main
- **Releases:** PyPI `powermcp` 0.4.1 (2026-10-19). First releases were in June 2026. **Development status: Alpha.** One PyPI maintainer. Published with Trusted Publishing and attestations. https://pypi.org/project/powermcp/
- **Python** 3.10–3.14. **Depends on** `mcp>=2,<3`; the `opendss` extra is `py_dss_toolkit`. https://raw.githubusercontent.com/Power-Agent/PowerMCP/main/pyproject.toml
- **Engines:** ANDES, Egret, GenX, HOPE, LTSpice, OpenDSS, PLEXOSDB, PSCAD, PSLF, PSSE, PowerFactory, PowerWorld, PyPSA, pandapower, surge, plus PowerIO for case conversion.
- **OpenDSS server:** `OpenDSS/opendss_mcp.py`, which uses `py_dss_toolkit` and `py_dss_interface`. https://github.com/Power-Agent/PowerMCP/tree/main/OpenDSS
  - Its tools fall into five groups:
    - Configuration: `compile_opendss_file`, `clear_all_opendss_memory`.
    - Model getters and editors: about 25 tools such as `get_buses_records` and `edit_element`.
    - Simulation: `solve_snapshot` only.
    - Results: about 25 voltage, power, loss and violation getters.
    - Plotly figures: two tools.
  - **No hosting-capacity, QSTS or time-series tool.** HC would need composing (loop: `add_element` PV, then `solve_snapshot`, then the violation getters), which is slow over MCP and chatty for the LLM.
  - About 50 tools means context-window cost (see §7), so gta should proxy an allowlisted subset.
- **Open issues** (all 2026): #129 OpenDSS 13Bus fails on Linux (fix merged 22 Oct), #76 PSCAD progress reporting, #75 PSCAD docs, #74 NARP connector, #60 GenX classifiers, #54 SIENNA connector. https://github.com/Power-Agent/PowerMCP/issues
- **Security posture:** it has a path policy (`POWERIO_MCP_ALLOWED_ROOTS`; the default is the start directory) and documents its own TOCTOU caveat. No SECURITY.md was visible (Security tab not inspected). The `powermcp install` wizard writes client configs, but gta should not use it, because gta owns the spawn.
- **Risk:** the Linux path for OpenDSS was only just fixed. Check that `py_dss_interface` works on Linux and in CI (my belief is that v2+ supports Linux; **unverified**).

### 3.2 Alternatives
- **ahmedelshazly27/opendss-mcp-server:** MIT, 3 stars, 54 commits, no releases. Uses OpenDSSDirect.py and "MCP 1.0". Has 20 tools, including **`analyze_capacity` (incremental hosting capacity with voltage and thermal limits)** and time-series. Roadmap items for 2026 are unchecked and test coverage is 41%. Small, single-author, probably on the v1 SDK. Useful as a reference design for an HC algorithm, not as a dependency. [verified: https://github.com/ahmedelshazly27/opendss-mcp-server]
- **XJTU-RL OpenDSS MCP** (`compile_dss_file`, `solve`, `get_voltages`, …). [unverified, listing only: https://mcp.so/servers/lmc-mcp-server]
- **grid_mcp** HF Space (pandapower/ANDES). [unverified: https://huggingface.co/spaces/JavadBayazi/grid_mcp/blob/main/README.md]
- **Option for gta:** write its own thin OpenDSS CLI adapter (OpenDSSDirect.py, BSD) for hosting capacity and keep PowerMCP federation for interactive exploration. That removes the proxy trust boundary from the critical HC path.

---

## 4. Upstream health of the other engines

### 4.1 PACTA (RMI r2dii)
- `r2dii.analysis` 0.5.3 on CRAN (2026-01-12), maintained by RMI. MIT. "Lifecycle: stable". 16 open issues, 13 stars. **Not archived or transferred.** [verified: https://github.com/RMI-PACTA/r2dii.analysis , https://cloud.r-project.org/web/packages/r2dii.analysis/index.html]
- Commit cadence is slow. In 2025–26 the commits were 2025-03-04, 2025-06-18/25, a dependabot bump on 2025-11-25, then 2026-01-09/12 (0.5.3 release). Authors: jacobvjk, cjyetman, jdhoffa. The project is in maintenance mode but alive. [verified: https://github.com/RMI-PACTA/r2dii.analysis/commits/main]
- `r2dii.data` 0.6.1 on CRAN (2025) ships **fake public data**, which suits CON-001 synthetic fixtures. [https://search.r-project.org/CRAN/packages/r2dii.data/index.html]
- Funded by EU LIFE and IKI (BMU). [verified: GitHub README]
- I found no 2026 RMI announcement about PACTA's future. [search: nothing found]

### 4.2 TRISK (Theia Finance Labs)
- `Theia-Finance-Labs/trisk.model`: **GPL-3.0**, 703 commits, 1 star, 3 forks, 2 issues and 5 PRs open. Installed via `pak::pak("Theia-Finance-Labs/trisk.model")`. **Not on CRAN, no releases, no Docker image.** The companion repo is `trisk.analysis`. [verified: https://github.com/Theia-Finance-Labs/trisk.model]
- Recent commits run 2026-06-03 to 2026-08-04 (NGFS 2024 GCAM scenarios, carbon-tax passthrough fix, CLAUDE.md added). **All by one author (jakubcervenka), so the bus factor is 1.** [verified: https://github.com/Theia-Finance-Labs/trisk.model/commits/main]
- Method paper: Baer, Caldecott, Kastl, Kleinnijenhuis, Ranger (2022), doi 10.2139/ssrn.4254114. [https://www.inet.ox.ac.uk/publications/trisk-a-climate-stress-test-for-transition-risk]
- **What this means for gta:** pin it by git SHA inside gta's own Docker image. GPL-3.0 applies to the image, but calling it via CLI/Docker does not make gta GPL; redistributing the image means meeting GPL source obligations (licence interpretation, not legal advice). Expect to vendor or fork if the maintainer stops.

### 4.3 REopt API (NREL, now NLR)
- **NREL is now the National Laboratory of the Rockies (NLR).** `developer.nlr.gov` went live 2026-03-02, brownouts on the old domain began 2026-05-01 (HTTP 410), and **`nrel.gov` DNS stopped resolving on 2026-05-29, with no redirect.** Existing API keys keep working. [verified: https://developer.nlr.gov/docs/nlr-domain-transition]
- REopt API v3 is the stable version; v1 and v2 were decommissioned on 2024-03-31. [https://developer.nlr.gov/docs/energy-optimization/reopt/v3/ ; https://github.com/NREL/REopt-Analysis-Scripts/discussions/148]
- The repo moved to the **NatLabRockies** org and releases are active: v3.17.4 (2025-12-16) through v3.23.0 (2026-08-26; Julia solver deps updated; API-key env vars renamed from NREL to NLR). Release dates come from GitHub, with years inferred. [verified: https://github.com/NatLabRockies/REopt_API/releases]
- I found no deprecation of the hosted REopt API. The 2025–26 news is about the rename and domain move. Federal funding risk was not investigated.

### 4.4 PySAM
- PyPI name is now **`NLR-PySAM`** (was `NREL-PySAM`). Latest is 8.0.0 (notes dated 2026-07-22, uploaded 2026-08-14) on SAM 2026.7.3 / SSC 308. [verified: https://pypi.org/project/NLR-PySAM/]
- Cadence: 6.0.0 (2024-12), 7.0.0 (2025-04), 7.1.0 (2025-07), 7.1.1 (2026-04), 8.0.0 (2026-07). That is about 2–3 releases a year, with a **major version roughly every SAM annual release** (breaking-change risk each year).
- Wheels: CPython 3.9–3.14 on Windows x64, Linux x64 and arm64, and macOS x64 and arm64. No sdist. **No Trusted Publishing or attestations on 8.0.0.**
- The Python import name is probably still `PySAM`, and whether the old `NREL-PySAM` name still receives uploads is unverified.

---

## 5. Provenance standards for the Evidence record

| Standard | What it models | Fit for "model run provenance" | Weight |
|---|---|---|---|
| **W3C PROV** (PROV-DM/PROV-O 2013 Rec; PROV-JSON 2013 Member Submission) | Entity, Activity, Agent; `used`, `wasGeneratedBy`, `wasDerivedFrom`, `wasAssociatedWith` | The conceptual base under everything else; maps 1:1 to the Evidence fields | Lightweight as concepts, heavy as RDF |
| **Workflow Run RO-Crate** (Process / Workflow / Provenance Run Crate profiles, v0.5) | JSON-LD (schema.org + PROV) packaging of a run: `CreateAction` with `instrument` (software@version), `object` (inputs), `result` (outputs), start/end times | **Best fit.** Its Process Run Crate is designed exactly for "a tool was run on inputs and made outputs", and a crate is a folder plus `ro-crate-metadata.json`, which suits offline reports | Light (one JSON-LD file) |
| **OpenLineage** (spec 1.x; facets) | RunEvent START/COMPLETE/FAIL on Job and Dataset with extensible facets | Built for data-pipeline observability (Airflow, Spark, Marquez). Event-stream oriented, no notion of numeric result values | Medium; needs a backend to be useful |
| **in-toto / SLSA** (Statement + predicate; SLSA Provenance v1 `https://slsa.dev/provenance/v1`) | Signed attestation that an artifact digest was produced by a builder from given materials | Good for **integrity and signing** of report artifacts. A custom predicate type can carry the Evidence. Not designed for scientific methods or lineage semantics | Light format, heavier signing toolchain |

Sources:
- W3C PROV: https://www.w3.org/submissions/2013/SUBM-prov-json-20130424/
- RO-Crate: https://www.researchobject.org/workflow-run-crate/profiles/ , https://w3id.org/ro/wfrun/provenance , PLoS ONE 19(9): e0309210 (2024)
- OpenLineage: https://openlineage.io/docs/spec/facets/job-facets/lineage , https://openlineage.io/docs/guides/facets
- in-toto: https://github.com/in-toto/attestation/blob/v1.0.2/spec/predicates , https://slsa.dev/blog/2023/05/in-toto-and-slsa

The 2025 version of the Run Crate profiles is unverified: v0.5 is the latest I confirmed, and some live pages showed 0.3/0.4.

**Recommendation (my synthesis):**
- Keep Evidence bespoke and minimal, but name the fields after PROV terms:
  - `engine@version` as `prov:wasAssociatedWith` (agent/software)
  - `input hash` as `used` entities with digests
  - `lineage` as `wasDerivedFrom`
  - `methods` as `prov:Plan`
- Provide a lossless **export to a Process Run Crate** (`ro-crate-metadata.json` beside each offline report).
- Optionally wrap the report digest in an in-toto Statement later, for signing.
- Skip OpenLineage unless a lineage backend is in scope.

---

## 6. Golden and regression testing of numerical models

### 6.1 Floating point across OS and BLAS
- Multithreaded BLAS (OpenBLAS, MKL, Accelerate) reduces in nondeterministic order, so the last bits drift run to run. Pin `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS` to 1 for goldens; NumPy reads them at its first BLAS call. Other causes are FMA, SIMD path (SSE/AVX) and intermediate precision. [unverified/secondary: https://sparho.readthedocs.io/en/latest/reproducibility.html , https://www.r-ccs.riken.jp/labs/lpnctrt/assets/img/lspanc2020jan_roman.pdf]
- Bitwise-reproducible BLAS exists in research (ExBLAS, ReproBLAS) but is not a drop-in. [https://hal.archives-ouvertes.fr/hal-01202396 , https://bebop.cs.berkeley.edu/reproblas/docs/talks/SC13.pdf]
- So goldens must compare with `rtol` plus `atol` per quantity, never bitwise, and record the BLAS vendor and thread count in Evidence.

### 6.2 MILP nondeterminism and version drift (REopt uses a MILP; REopt.jl uses HiGHS or Cbc)
- HiGHS developers (July 2025): deterministic parallel MIP was "work in progress"; the concurrent solver is nondeterministic, and repeated runs "are not guaranteed to find the same optimal solution". [unverified/secondary: https://jump.dev/open-energy-modeling/2025/07/21/oem_update/]
- An arXiv 2026 paper claims a deterministic parallel B&B for HiGHS, but whether it was merged is unknown. [https://arxiv.org/pdf/2604.09556]
- Practice:
  - Compare the **objective** within `max(mip_rel_gap × |obj|, atol)`, not exact decision variables, because alternate optima make sizing vectors non-unique.
  - Compare aggregate outputs (NPV, kW sized) with a looser tolerance.
  - Record solver name, version, gap, threads and seed in Evidence.
  - For the hosted REopt API, the solver version is server-side and changes with releases (e.g. v3.23.0 "updated Julia solver dependencies", https://github.com/NatLabRockies/REopt_API/releases). Goldens against the hosted API **will drift**, so run them as scheduled or nightly canaries, not merge gates. Record-and-replay the HTTP responses for merge-gate tests.

### 6.3 Snapshot tooling
- **pytest-regressions** `num_regression.check(data, default_tolerance=dict(atol=…, rtol=…), tolerances={col: …})` gives per-column atol/rtol over CSV-stored arrays. `dataframe_regression` is similar, and `--force-regen` updates goldens. **Best fit for numeric goldens.** [https://pytest-regressions.readthedocs.io/en/latest/api.html]
- **pytest-regtest** snapshot `check` takes `atol`/`rtol`; the defaults are 0.0, so set them explicitly. [https://pytest-regtest.readthedocs.io/en/latest/snapshot_numpy/]
- **syrupy** has no built-in tolerance. The options are to round before snapshotting or to use `path_type(types=(float,), replacer=…)` matchers. It suits structural snapshots (Evidence JSON shape, tool schemas, the `tools/list` hash), not numbers. [https://pypi.org/project/syrupy/ , https://github.com/syrupy-project/syrupy]
- Suggested split:
  - **syrupy:** the tool catalogue and schema snapshot, which doubles as rug-pull detection for PowerMCP.
  - **pytest-regressions:** engine numbers.
  - **Tolerances** live next to each golden, with the reason in a comment.

---

## 7. Evaluating MCP servers with LLMs

- **Anthropic, "Writing effective tools for agents — with agents":**
  - Prototype, build an eval of realistic multi-step tasks, run agents and read their transcripts, then let an agent improve the descriptions.
  - Consolidate fine-grained tools into task-level tools.
  - Return high-signal, token-efficient results (paging, truncation, concise/detailed modes).
  - Use namespaced tool names.
  - [https://www.anthropic.com/engineering/writing-tools-for-agents ; points beyond the headline principles come from my own reading, unverified today]
- **Tool-description quality:** "MCP Tool Descriptions Are Smelly!" (arXiv 2602.14878, v3 2026-05-31) studied 856 tools on 103 servers. **97.1% had at least one smell and 56% had an unclear purpose.** Augmented descriptions gave +5.85 pp median success but +67% steps and a regression in 16.7% of cases. Compact variants kept most of the gain. [verified: https://www.arxiv.org/abs/2602.14878]
- **mcp-tef** (Stacklok) scores descriptions for clarity, completeness and conciseness. [unverified: https://dev.to/stacklok/introducing-mcp-tef-testing-your-mcp-tool-descriptions-before-they-cause-problems-fan]
- **Benchmarks** to borrow task design from: MCP-Universe (Salesforce; 11 real servers, execution-based evaluators; GPT-5 at 44%) https://arxiv.org/pdf/2508.14704 and MCP-Bench (Accenture; 28 servers, 250 tools; scores schema understanding, planning and completion) https://huggingface.co/papers/2508.20453 , github.com/Accenture/mcp-bench.
- **MCP Inspector:**
  - Official interactive debugger: `npx @modelcontextprotocol/inspector`, Node ≥22.19 per the current docs. https://modelcontextprotocol.io/docs/tools/inspector
  - CLI mode (`--cli … --method tools/list`) is usable in CI. [unverified: https://glama.ai/mcp/servers/@roychri/mcp-server-asana/blob/2f29224b1a409dc01eb2f3dd25480695f55232cc/HOW-TO-TEST-MCP-ON-CLI.md]
  - Must be ≥0.14.1 (CVE-2025-49596).
- **Official conformance suite** `@modelcontextprotocol/conformance` (client and server modes). 2026-07-28 scenarios were alpha-only as of July 2026. [unverified: https://qaskills.sh/blog/mcp-official-conformance-suite-server-guide-2026]
- **Context bloat:**
  - Three MCP servers were measured using 143k of a 200k context.
  - Tool-selection accuracy fell from 43% to under 14% as tool count grew.
  - Claude Code defers MCP tools to on-demand search once they exceed 10% of context.
  - Anthropic's Tool Search reportedly cut about 77k to about 8.7k tokens.
  - Anthropic's "Code execution with MCP" reports 150k to 2k tokens on its demo task.
  - [mostly unverified/secondary: https://getunblocked.com/blog/mcp-tool-overload/ , https://github.com/anthropics/claude-code/issues/40314 , https://www.anthropic.com/engineering/code-execution-with-mcp]
  - Rule-of-thumb advice is 10–15 tools active at once (opinion).
- **What this means for gta:**
  - Keep the hub surface small and task-shaped (e.g. one `opendss.hosting_capacity` instead of about 50 PowerMCP getters).
  - Snapshot the total `tools/list` token count in CI as a budget.
  - Build a small eval set (synthetic tasks, execution-checked against goldens).
  - Run the eval across at least 2 client models on each tool-description change.
