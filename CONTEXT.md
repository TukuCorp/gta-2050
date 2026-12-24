# gta-2050

gta-2050 lets AI agents run open-source energy-transition and climate-finance engines through one hub, and keeps an audit trail behind every number they produce.

## Language

### Running engines

**Engine**:
An upstream open-source program that does the modelling, such as REopt, PySAM, PACTA, TRISK or OpenDSS. gta-2050 never changes an engine; it only calls it.
_Avoid_: tool, model, solver

**Hub**:
The single MCP server that exposes every loaded part to agents. It knows no engine by name.
_Avoid_: server, gateway, platform

**MCP tool**:
An operation the hub offers to agents, such as starting a run or rendering a report.
_Avoid_: tool (alone), endpoint, command

**Run**:
One call to one engine with one set of inputs, from start to result. Each run has a run id and produces exactly one Evidence record.
_Avoid_: job, task, execution

**Federated server**:
Another project's MCP server that the hub passes calls through to, limited to an allowlisted set of its MCP tools. Deferred to v0.2 (DEC-006, revised 2026-11-19).
_Avoid_: proxy, upstream server

**Doctor**:
The check that tells a user whether their machine is ready to run engines: keys, Docker and Python.
_Avoid_: setup check, preflight

### Parts

**Part**:
A self-contained folder the hub loads: an adapter, a playbook, a report view or a data pack. Every part is either a built-in or a mod.
_Avoid_: plugin, extension, module, component

**Adapter**:
A part that makes one engine runnable through the hub, described by its manifest.
_Avoid_: wrapper, connector, driver

**Manifest**:
The `adapter.yaml` file that declares what an adapter's engine needs, accepts and returns.
_Avoid_: config, spec file

**Playbook**:
A part that tells an agent how to chain runs to answer one practitioner question. The agent does the chaining, or runs the playbook as one fixed chain with `run_playbook` (ADR 0035); gta-2050 has no general workflow engine.
_Avoid_: workflow, pipeline, recipe

**Report view**:
A part that turns a playbook's Evidence chain into a report. A report view mod draws in a frame inside the report; gta still draws the audit trail around it.
_Avoid_: template, theme

**Data pack**:
A part that supplies inputs such as tariffs, load profiles or scenarios.
_Avoid_: dataset, context pack

**Built-in**:
A part that ships with gta-2050.
_Avoid_: core, default, official

**Mod**:
A part that a user adds and that does not ship with gta-2050. Mods are trusted code and run without a sandbox.
_Avoid_: plugin, add-on, custom part

**Creator guide**:
The instructions a user's own agent reads to build a mod and pass the conformance check. A human approves every mod before it is installed.
_Avoid_: creator mode, wizard

**Mod stamp**:
The mark on a report that names each mod, with its content hash, whose runs appear in the result's lineage, and the report view mod that drew part of the page. The report computes it; Evidence records do not store it (ADR 0009).
_Avoid_: watermark, badge

### Status

**Wrap status**:
Where a part or catalog entry stands on the ladder listed → stub → wrapped → certified.
_Avoid_: maturity, level, tier

**Listed**:
A catalog entry with metadata and a wrappability score but no adapter yet.

**Stub**:
A part the hub lists but will not run: it fails to load, or it is a mod with no conformance pass recorded for its current content.
_Avoid_: draft, beta

**Wrapped**:
A part that loads and that the hub will run: a built-in, or a mod whose current content passed the conformance check. A mod can rise no higher.

**Certified**:
A wrapped built-in that is golden-tested and used in a flagship.
_Avoid_: verified, approved, official

**Conformance check**:
`gta check`: the load gate, then a real run of each run type's example input. A mod must pass it before the hub runs it. Not the hub's own conformance tests in `tests/conformance/`, which CI runs on the hub.
_Avoid_: validation, lint

### Audit trail

**Evidence record**:
The provenance record of one run: inputs, engine and version, assumptions, warnings and results, with links to the Evidence records it used.
_Avoid_: result, output, log

**Lineage**:
The chain of Evidence records a result was derived from.
_Avoid_: history, trace

**Audit trail**:
The parts of every result that no mod may change: the Evidence record format, the lineage, the mod stamp and the limitations note.
_Avoid_: audit spine, provenance (alone)

**Limitations note**:
The statement on every report that its numbers are model estimates, not investment, financial or engineering advice.
_Avoid_: disclaimer

**Report**:
The single offline HTML page that answers a playbook's question and shows its charts, assumptions, lineage and limitations note.
_Avoid_: dashboard, output

### Flagships

**Flagship**:
One of the three end-to-end use cases gta-2050 is built to showcase: corporate PPA, bank alignment and stress, and feeder hosting capacity.
_Avoid_: demo, use case, scenario

**Alpha flagship**:
A flagship that ships but is labelled unfinished; bank and grid in v0.1.
_Avoid_: preview, experimental

**Beta flagship**:
A flagship whose whole chain is golden-tested in CI and has a recorded run, but that nobody has used on real work yet; bank in v0.2.
_Avoid_: preview, experimental

**PPA (power purchase agreement)**:
A long-term contract to buy electricity from a generator at an agreed price. On-site means the generator sits at the buyer's site; offsite and virtual mean it does not.
_Avoid_: power contract, offtake deal

**Offtaker**:
The party that buys the electricity under a PPA.
_Avoid_: buyer, customer, client

**Owner**:
The party that builds and owns the generator under a PPA and is paid by the offtaker.
_Avoid_: developer, IPP, third party

**Hosting capacity**:
How much new generation a distribution feeder can take before limits such as voltage or thermal ratings are exceeded.
_Avoid_: grid capacity, headroom

**Alignment**:
How closely a loan book's financed production follows a climate scenario's pathway.
_Avoid_: Paris alignment, portfolio alignment

**Transition stress**:
The modelled loss in a loan book's value under a transition scenario.
_Avoid_: stress test (alone), climate risk

### Catalog

**Catalog**:
The scored list of transition engines gta-2050 knows about, whether or not they have an adapter.
_Avoid_: registry, directory, index

**Catalog entry**:
One engine in the catalog, with its metadata, wrappability score and wrap status.
_Avoid_: listing, record

**Wrappability score**:
A 0–12 score of how well an engine suits wrapping: alive, licence, interface, synthetic data, fit to a flagship, and cost to run.
_Avoid_: agent-readiness, quality score

**Seed list**:
The hand-kept list of engines added to the catalog because the outside sources miss them.
_Avoid_: allowlist, extras

**Wrap request**:
An outside nomination of an engine for the catalog, judged on the wrappability score.
_Avoid_: tool request, suggestion
