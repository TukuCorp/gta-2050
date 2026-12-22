"""The Process Run Crate beside each report: its lineage as RO-Crate JSON-LD (ADR 0016).

Files stay where gta wrote them, outside the crate, so each is a `#` entity, not a data entity,
with its path from the data root as `localPath` (RO-Crate 1.3, Data Entities).
"""

import hashlib
import json
import urllib.parse
from pathlib import Path
from typing import Any, cast

from hub import evidence, runs
from hub.loader import View
from hub.runs import InputError

RO_CRATE = "https://w3id.org/ro/crate/1.3"
PROFILE = "https://w3id.org/ro/wfrun/process/0.6"
CONTEXT = [f"{RO_CRATE}/context", "https://w3id.org/ro/terms/workflow-run/context"]
METADATA = "ro-crate-metadata.json"
LICENSE = "gta grants no licence for these results; an input's licence, if known, is on its file."


def folder(report: Path) -> Path:
    return report.with_suffix(".crate")


def _ref(entity_id: str) -> dict[str, str]:
    return {"@id": entity_id}


def _visible(value: Any) -> Any:
    """Every string in the crate stripped of hidden characters, as on the page (T14)."""
    if isinstance(value, str):
        return evidence.visible(value)
    if isinstance(value, list):
        return [_visible(item) for item in cast(list[Any], value)]
    if isinstance(value, dict):
        return {k: _visible(v) for k, v in cast(dict[str, Any], value).items()}
    return value


class _Graph(dict[str, dict[str, Any]]):
    def add(self, entity: dict[str, Any]) -> dict[str, str]:
        """Added once; a later mention adds the properties the first one lacked."""
        self[entity["@id"]] = entity | self.get(entity["@id"], {})
        return _ref(entity["@id"])

    def file(self, sha256: str, media_type: str, path: str | None, **more: str) -> dict[str, str]:
        """A file by its path from the data root, or by its hash when its record names no path."""
        entity_id = f"#{path}" if path else f"#sha256-{sha256}"
        if self.get(entity_id, {"sha256": sha256})["sha256"] != sha256:
            raise InputError(f"the lineage records two different sha256 for {path}")
        name = path.rsplit("/", 1)[-1] if path else f"sha256 {sha256}"
        entity = {"@id": entity_id, "@type": "File", "name": name, "sha256": sha256}
        entity |= {"encodingFormat": media_type} | ({"localPath": path} if path else {}) | more
        return self.add(entity)

    def action(self, record: dict[str, Any], record_sha256: str) -> dict[str, str]:
        activity, entity = record["activity"], record["entity"]
        run_id, adapter, engine = activity["run_id"], activity["adapter"], activity["engine"]
        origin = "a mod, not reviewed by gta" if adapter["origin"] == "mod" else "built in"
        tool = f"{engine['name']} {engine['version']}"
        instrument = {"@id": f"#engine-{urllib.parse.quote(tool)}", "@type": "SoftwareApplication"}
        instrument |= {"name": engine["name"], "softwareVersion": engine["version"]}
        used = [
            self.file(
                u["sha256"],
                u["media_type"],
                u.get("path"),
                **({"license": u["licence"]} if "licence" in u else {}),
            )
            for u in record["used"]
        ]
        made: list[dict[str, str]] = []
        if "raw_result" in entity:
            raw = entity["raw_result"]
            made.append(self.file(raw["sha256"], raw["media_type"], runs.path(run_id, raw["path"])))
        status = "Failed" if activity["status"] == "failed" else "Completed"
        record_path = runs.path(run_id, runs.RECORD)
        action: dict[str, Any] = {
            "@id": f"#{run_id}",
            "@type": "CreateAction",
            "name": f"{adapter['name']} {activity['run_type']} ({run_id})",
            "description": (
                f"Run by the {adapter['name']} {adapter['version']} adapter ({origin}), "
                f"content hash {adapter['content_hash']}. gta's Evidence record of the run "
                "is its subjectOf."
            ),
            "instrument": self.add(instrument),
            "object": used,
            "result": made,
            "startTime": activity["started_at"],
            "endTime": activity["ended_at"],
            "actionStatus": _ref(f"http://schema.org/{status}ActionStatus"),
            "subjectOf": self.file(record_sha256, "application/json", record_path),
        }
        if "error" in activity:
            action["error"] = activity["error"]
        return self.add(action)


def metadata(
    records: list[dict[str, Any]],
    title: str,
    report: str,
    report_sha256: str,
    data_root: Path,
    view: View | None,
) -> str:
    """The crate's `ro-crate-metadata.json` for a report and its lineage's records."""
    graph = _Graph()
    page = graph.file(report_sha256, "text/html", f"reports/{report}")
    if view:  # it drew part of the page and made no result, so it is no run's action
        drawn = {"@id": f"#view-{view.content_hash}", "@type": "SoftwareApplication"}
        drawn |= {"name": view.manifest["name"], "softwareVersion": view.manifest["version"]}
        about = f"A gta report view (a mod, not reviewed by gta), content hash {view.content_hash}."
        graph[page["@id"]]["isBasedOn"] = graph.add(drawn | {"description": about})
    actions: list[dict[str, str]] = []
    for record in records:
        run_id = record["evidence_id"]
        stored = runs.read_file(run_id, runs.folder(run_id, data_root) / runs.RECORD)
        actions.append(graph.action(record, hashlib.sha256(stored).hexdigest()))
    root = {
        "@id": "./",
        "@type": "Dataset",
        "name": title,
        "description": (
            f"How gta-2050 {evidence.version()} made {report}: each run in its lineage, its "
            "engine, and the files it used and made. A file's localPath is its path from the gta "
            "data root; the files are not copied into this crate."
        ),
        "datePublished": evidence.now(),
        "license": LICENSE,
        "conformsTo": _ref(PROFILE),
        "mainEntity": page,
        "mentions": actions,
        "hasPart": [_ref(i) for i, e in graph.items() if e["@type"] == "File"],
    }
    descriptor = {"@id": METADATA, "@type": "CreativeWork", "about": _ref("./")}
    profile = {"@id": PROFILE, "@type": "CreativeWork", "name": "Process Run Crate"}
    entities = [descriptor | {"conformsTo": _ref(RO_CRATE)}, root, profile | {"version": "0.6"}]
    document = {"@context": CONTEXT, "@graph": [*entities, *graph.values()]}
    return json.dumps(_visible(document), indent=1, ensure_ascii=False) + "\n"
