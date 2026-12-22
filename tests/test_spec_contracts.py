import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator

SPEC = Path(__file__).resolve().parents[1] / "spec"
EXAMPLES = SPEC / "examples"
ADAPTERS = SPEC.parent / "adapters"
REAL_MANIFESTS = sorted(ADAPTERS.glob("*/adapter.yaml"))
SCHEMAS = ("adapter", "run-output", "evidence", "view")
EXAMPLE_SCHEMAS = {
    "reopt-api.run-output.json": "run-output",
    "reopt-api.evidence.json": "evidence",
    "pysam-mod.evidence.json": "evidence",
    "pysam.evidence.json": "evidence",
    "pacta.evidence.json": "evidence",
    "trisk.evidence.json": "evidence",
    "opendss-hca.evidence.json": "evidence",
}
EVIDENCE_EXAMPLES = [n for n, schema in EXAMPLE_SCHEMAS.items() if schema == "evidence"]


def manifest_path(adapter: str) -> Path:
    """The real manifest once the adapter exists; the spec example until then."""
    real = ADAPTERS / adapter / "adapter.yaml"
    return real if real.is_file() else EXAMPLES / f"{adapter}.adapter.yaml"


def load(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    return yaml.safe_load(text) if path.suffix == ".yaml" else json.loads(text)


def validator(name: str) -> Draft202012Validator:
    return Draft202012Validator(load(SPEC / f"{name}.schema.json"))


def errors(name: str, doc: Any) -> list[str]:
    return [e.message for e in validator(name).iter_errors(doc)]  # pyright: ignore[reportUnknownMemberType]


@pytest.mark.parametrize("name", SCHEMAS)
def test_schema_is_valid_draft_2020_12_with_its_own_id_and_version(name: str) -> None:
    schema = load(SPEC / f"{name}.schema.json")

    Draft202012Validator.check_schema(schema)
    assert schema["$id"].endswith(f"/{name}.schema.json")
    assert schema["properties"]["schema_version"]["const"] == "0.1"


@pytest.mark.parametrize(("example", "schema"), EXAMPLE_SCHEMAS.items())
def test_example_matches_its_schema(example: str, schema: str) -> None:
    assert errors(schema, load(EXAMPLES / example)) == []


@pytest.mark.parametrize("path", REAL_MANIFESTS, ids=lambda p: p.parent.name)
def test_real_manifest_matches_the_adapter_schema(path: Path) -> None:
    assert errors("adapter", load(path)) == []


def test_every_example_is_checked() -> None:
    assert {p.name for p in EXAMPLES.iterdir()} == set(EXAMPLE_SCHEMAS)


@pytest.mark.parametrize("field", ["mods", "limitations_note", "wasDerivedFrom", "evidence_id"])
def test_adapter_output_cannot_carry_audit_trail_fields(field: str) -> None:
    output = load(EXAMPLES / "reopt-api.run-output.json")
    output[field] = []

    assert errors("run-output", output) != []


def test_manifest_cannot_declare_its_own_wrap_status_or_origin() -> None:
    for field, value in (("status", "certified"), ("origin", "built-in")):
        manifest = load(manifest_path("pysam"))
        manifest[field] = value
        assert errors("adapter", manifest) != [], field


def test_manifest_names_secrets_but_never_holds_their_values() -> None:
    manifest = load(manifest_path("reopt-api"))
    manifest["secrets"] = [{"env": "NLR_DEVELOPER_API_KEY", "value": "abc123"}]

    assert errors("adapter", manifest) != []


def test_manifest_command_is_an_argv_list_not_a_shell_string() -> None:
    manifest = load(manifest_path("pysam"))
    manifest["command"] = "python -m gta_pysam && rm -rf /"

    assert errors("adapter", manifest) != []


@pytest.mark.parametrize(
    "field",
    [
        "entity",
        "activity",
        "agent",
        "used",
        "wasDerivedFrom",
        "limitations_note",
    ],
)
def test_evidence_requires_every_audit_trail_field(field: str) -> None:
    evidence = load(EXAMPLES / "reopt-api.evidence.json")
    del evidence[field]

    assert errors("evidence", evidence) != []


def test_evidence_carries_no_mods_array_because_reports_compute_the_stamp() -> None:
    evidence = load(EXAMPLES / "reopt-api.evidence.json")
    evidence["mods"] = []

    assert errors("evidence", evidence) != []


def test_a_mod_run_is_marked_by_its_adapter_origin_and_hash() -> None:
    built_in = load(EXAMPLES / "reopt-api.evidence.json")["activity"]["adapter"]
    mod = load(EXAMPLES / "pysam-mod.evidence.json")["activity"]["adapter"]
    unknown = load(EXAMPLES / "pysam-mod.evidence.json")
    unknown["activity"]["adapter"]["origin"] = "federated"

    assert built_in["origin"] == "built-in"
    assert mod["origin"] == "mod"
    assert errors("evidence", unknown) == ["'federated' is not one of ['built-in', 'mod']"]


@pytest.mark.parametrize("name", EVIDENCE_EXAMPLES)
def test_evidence_id_is_the_run_id(name: str) -> None:
    evidence = load(EXAMPLES / name)

    assert evidence["evidence_id"] == evidence["activity"]["run_id"]


def test_evidence_examples_have_distinct_run_ids() -> None:
    ids = [load(EXAMPLES / name)["evidence_id"] for name in EVIDENCE_EXAMPLES]

    assert len(set(ids)) == len(ids)


def test_trisk_stress_derives_from_the_pacta_alignment_run() -> None:
    pacta = load(EXAMPLES / "pacta.evidence.json")
    trisk = load(EXAMPLES / "trisk.evidence.json")

    assert trisk["wasDerivedFrom"] == [pacta["evidence_id"]]
    pacta_output = pacta["entity"]["raw_result"]["sha256"]
    assert pacta_output in [used["sha256"] for used in trisk["used"]]


@pytest.mark.parametrize("adapter", ["reopt-api", "pysam", "pacta", "trisk", "opendss-hca"])
def test_built_in_evidence_matches_its_manifest(adapter: str) -> None:
    manifest = load(manifest_path(adapter))
    activity = load(EXAMPLES / f"{adapter}.evidence.json")["activity"]

    assert activity["adapter"]["name"] == manifest["name"]
    assert activity["adapter"]["version"] == manifest["version"]
    assert activity["engine"]["name"] == manifest["engine"]["name"]
    assert activity["run_type"] in [rt["name"] for rt in manifest["run_types"]]


def test_mod_example_derives_from_the_reopt_run() -> None:
    reopt = load(EXAMPLES / "reopt-api.evidence.json")
    pysam = load(EXAMPLES / "pysam-mod.evidence.json")

    assert pysam["wasDerivedFrom"] == [reopt["evidence_id"]]


@pytest.mark.parametrize("item", ["gta_pysam; rm -rf /", "$(whoami)", "a|b", "`id`"])
def test_manifest_command_items_reject_shell_metacharacters(item: str) -> None:
    manifest = load(manifest_path("pysam"))
    manifest["command"] = ["python", "-m", item]

    assert errors("adapter", manifest) != []


def test_docker_runtime_needs_an_image_pinned_by_digest() -> None:
    manifest = load(manifest_path("pysam"))
    manifest["runtime"] = {"kind": "docker", "image": "rocker/r-ver:latest"}

    assert errors("adapter", manifest) != []


@pytest.mark.parametrize("path", ["../other/x.json", "/abs/x.json", "schemas/../../x.json"])
def test_run_type_schemas_stay_inside_the_adapter_folder(path: str) -> None:
    manifest = load(manifest_path("pysam"))
    manifest["run_types"][0]["input_schema"] = path

    assert errors("adapter", manifest) != []


@pytest.mark.parametrize(
    "path", [".", "..", "../x", "/etc/passwd", "CON", "nul.json", "raw.json\n"]
)
def test_raw_result_stays_inside_the_run_folder(path: str) -> None:
    output = load(EXAMPLES / "reopt-api.run-output.json")
    output["raw_result"]["path"] = path
    evidence = load(EXAMPLES / "reopt-api.evidence.json")
    evidence["entity"]["raw_result"]["path"] = path

    assert errors("run-output", output) != []
    assert errors("evidence", evidence) != []


def test_timestamps_and_urls_are_checked() -> None:
    evidence = load(EXAMPLES / "reopt-api.evidence.json")
    evidence["activity"]["started_at"] = "yesterday"
    manifest = load(manifest_path("reopt-api"))
    manifest["engine"]["source"] = "not a url"

    assert errors("evidence", evidence) != []
    assert errors("adapter", manifest) != []


@pytest.mark.parametrize("item", ["python\n", "a b", "(x)", "it's", "*"])
def test_manifest_command_items_are_plain_tokens(item: str) -> None:
    manifest = load(manifest_path("pacta"))
    manifest["command"] = [item]

    assert errors("adapter", manifest) != []


def test_hosted_api_runtime_needs_a_base_url() -> None:
    manifest = load(manifest_path("reopt-api"))
    del manifest["runtime"]["base_url"]

    assert errors("adapter", manifest) != []


def test_failed_run_needs_an_error_and_succeeded_run_needs_results() -> None:
    failed = load(EXAMPLES / "reopt-api.evidence.json")
    failed["activity"]["status"] = "failed"
    succeeded = load(EXAMPLES / "reopt-api.evidence.json")
    del succeeded["entity"]["raw_result"]

    assert errors("evidence", failed) != []
    assert errors("evidence", succeeded) != []


def test_succeeded_run_output_cannot_carry_an_error() -> None:
    output = load(EXAMPLES / "reopt-api.run-output.json")
    output["error"] = {"message": "should not be here"}

    assert errors("run-output", output) != []


def test_missing_status_reports_only_the_missing_status() -> None:
    evidence = load(EXAMPLES / "reopt-api.evidence.json")
    del evidence["activity"]["status"]
    del evidence["entity"]["raw_result"]

    assert errors("evidence", evidence) == ["'status' is a required property"]


def test_versions_and_names_cannot_be_empty() -> None:
    evidence = load(EXAMPLES / "reopt-api.evidence.json")
    evidence["activity"]["engine"]["version"] = ""
    manifest = load(manifest_path("pysam"))
    manifest["engine"]["version"] = ""

    assert errors("evidence", evidence) != []
    assert errors("adapter", manifest) != []


@pytest.mark.parametrize(
    "launcher",
    [
        "docker",
        "podman",
        "sh",
        "bash",
        "cmd",
        "powershell",
        "env",
        "CMD",
        "docker.cmd",
        "sh.",
        "busybox",
    ],
)
def test_manifest_command_cannot_start_with_a_launcher_or_shell(launcher: str) -> None:
    manifest = load(manifest_path("pacta"))
    manifest["command"] = [launcher, "run", "x"]

    assert errors("adapter", manifest) != []


def test_python_adapter_command_starts_with_python_so_the_hub_can_pin_the_interpreter() -> None:
    manifest = load(manifest_path("pysam"))
    manifest["command"] = ["gta-pysam"]

    assert errors("adapter", manifest) != []


@pytest.mark.parametrize(
    "name", ["PATH", "PYTHONPATH", "PYTHONSTARTUP", "LD_PRELOAD", "SYSTEMROOT"]
)
def test_secret_names_cannot_steer_the_child_process(name: str) -> None:
    manifest = load(manifest_path("reopt-api"))
    manifest["secrets"][0]["env"] = name

    assert errors("adapter", manifest) != []


@pytest.mark.parametrize(
    "path",
    ["con.json", "schemas/nul.json", "schemas/com1.json", "a.json\n", "-x.json", "a./b.json"],
)
def test_schema_paths_reject_windows_device_names_newlines_and_flags(path: str) -> None:
    manifest = load(manifest_path("pysam"))
    manifest["run_types"][0]["result_schema"] = path

    assert errors("adapter", manifest) != []


@pytest.mark.parametrize(
    "path",
    [
        "finance.json",
        "C:/inputs/finance.json",
        "runs/x/raw.json",
        "inputs/../x",
        "runs/run_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/../../x",
        "inputs/a.csv\n",
        "inputs/CON.csv",
    ],
)
def test_used_paths_sit_under_inputs_or_a_run_folder(path: str) -> None:
    evidence = load(EXAMPLES / "pysam-mod.evidence.json")
    evidence["used"][1]["path"] = path

    assert errors("evidence", evidence) != []


def test_free_text_in_evidence_and_run_output_is_bounded() -> None:
    evidence = load(EXAMPLES / "reopt-api.evidence.json")
    evidence["warnings"] = ["x" * 2001]
    failed = load(EXAMPLES / "reopt-api.evidence.json")
    failed["activity"].update(status="failed", error="e" * 4001)
    output = load(EXAMPLES / "reopt-api.run-output.json")
    output["assumptions"] = ["aaa"] * 201

    assert errors("evidence", evidence) != []
    assert errors("evidence", failed) == [f"'{'e' * 4001}' is too long"]
    assert errors("run-output", output) != []


def test_built_in_pysam_run_reads_a_licensed_generation_profile() -> None:
    evidence = load(EXAMPLES / "pysam.evidence.json")
    profile = [u for u in evidence["used"] if u["role"] == "generation_profile"]

    assert len(profile) == 1
    assert profile[0]["licence"] == "CC0-1.0"


def test_identifiers_reject_a_trailing_newline() -> None:
    evidence = load(EXAMPLES / "reopt-api.evidence.json")
    evidence["wasDerivedFrom"] = [evidence["evidence_id"] + "\n"]
    manifest = load(manifest_path("reopt-api"))
    manifest["name"] = "reopt-api\n"
    secret = load(manifest_path("reopt-api"))
    secret["secrets"][0]["env"] = "NLR_KEY\n"

    assert errors("evidence", evidence) != []
    assert errors("adapter", manifest) != []
    assert errors("adapter", secret) != []


def test_docker_image_cannot_smuggle_a_flag_and_later_argv_items_reject_newlines() -> None:
    digest = "@sha256:" + "0" * 64
    flag_image = load(manifest_path("pacta"))
    flag_image["runtime"]["image"] = "-v/:/h" + digest
    newline_arg = load(manifest_path("pysam"))
    newline_arg["command"] = ["python", "-m", "gta_pysam\n"]

    assert [m.split(" does not match")[0] for m in errors("adapter", flag_image)] == [
        f"'-v/:/h{digest}'"
    ]
    assert errors("adapter", newline_arg) != []


def test_hosted_api_adapter_also_runs_under_the_pinned_python() -> None:
    manifest = load(manifest_path("reopt-api"))
    manifest["command"] = ["node", "reopt.js"]

    assert errors("adapter", manifest) != []


def test_adapter_names_cannot_be_windows_device_names() -> None:
    manifest = load(manifest_path("reopt-api"))
    manifest["name"] = "con"

    assert errors("adapter", manifest) != []


def test_evidence_text_lists_are_capped_and_engines_may_use_mixed_case_programs() -> None:
    evidence = load(EXAMPLES / "reopt-api.evidence.json")
    evidence["assumptions"] = ["ok"] * 201
    manifest = load(manifest_path("pacta"))
    manifest["command"] = ["Rscript", "run.R"]

    assert errors("evidence", evidence) != []
    assert errors("adapter", manifest) == []
