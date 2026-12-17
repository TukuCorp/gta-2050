"""Tests for scripts/launch_public_repo.py (M6 public launch kit)."""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

from scripts import launch_public_repo

ROOT = Path(__file__).resolve().parents[2]


def _seed_private_fixture_repo(tmp_path: Path) -> Path:
    """Create a disposable git repo from HEAD with noreply identity so CI always passes."""
    if "https://github.com/TukuCorp/gta-2050" in (ROOT / "CITATION.cff").read_text(
        encoding="utf-8"
    ):
        pytest.skip("repo is already launched as TukuCorp/gta-2050")
    repo = tmp_path / "source-repo"
    zip_path = tmp_path / "head.zip"
    subprocess.run(
        ["git", "archive", "--format=zip", "-o", str(zip_path), "HEAD"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(repo)
    zip_path.unlink()

    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.name", "Test Maintainer"], cwd=repo, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "config", "user.email", "12345+test@users.noreply.github.com"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "chore: fixture snapshot"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    return repo


def test_prepare_exports_clean_public_tree_and_flips_launch_config(tmp_path: Path) -> None:
    source = _seed_private_fixture_repo(tmp_path)
    dest = tmp_path / "gta-2050-export"
    empty_denylist = tmp_path / "denylist.txt"
    empty_denylist.write_text("# empty\n", encoding="utf-8")

    # Refuses empty denylist unless explicitly allowed.
    with pytest.raises(launch_public_repo.LaunchError, match="empty"):
        launch_public_repo.prepare(
            source_repo=source,
            dest=dest,
            ref="HEAD",
            denylist=empty_denylist,
            allow_empty_denylist=False,
            run_tests=False,
        )

    assert not dest.exists()

    launch_public_repo.prepare(
        source_repo=source,
        dest=dest,
        ref="HEAD",
        denylist=empty_denylist,
        allow_empty_denylist=True,
        run_tests=False,
    )

    # Fresh git repo with staged files and zero commits (Tung signs the launch commit).
    log = subprocess.run(
        ["git", "rev-list", "--all", "--count"],
        cwd=dest,
        capture_output=True,
        text=True,
        check=True,
    )
    assert log.stdout.strip() == "0"
    staged = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=dest,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "README.md" in staged.stdout.splitlines()

    # Public URLs updated from TukuCorp/gta to TukuCorp/gta-2050.
    readme = (dest / "README.md").read_text(encoding="utf-8")
    assert "https://github.com/TukuCorp/gta-2050.git && cd gta-2050" in readme
    assert "https://github.com/TukuCorp/gta.git" not in readme

    cff: dict[str, Any] = yaml.safe_load((dest / "CITATION.cff").read_text(encoding="utf-8"))
    assert cff["repository-code"] == "https://github.com/TukuCorp/gta-2050"

    mcpb: dict[str, Any] = json.loads((dest / "mcpb" / "manifest.json").read_text(encoding="utf-8"))
    assert mcpb["repository"]["url"] == "https://github.com/TukuCorp/gta-2050"

    # Release workflows stay dispatch-only until the v0.1.0 release (ADR 0026).
    for workflow in ("release-please.yml", "publish.yml"):
        wf: dict[Any, Any] = yaml.safe_load(
            (dest / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
        )
        assert set(cast(dict[str, Any], wf.get("on", wf.get(True))).keys()) == {"workflow_dispatch"}

    # Exported repo's own launch-config tests pass against the exported tree.
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", *launch_public_repo.LAUNCH_TESTS, "-q"],
        cwd=dest,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_prepare_blocks_export_on_denylist_match_and_cleans_up(tmp_path: Path) -> None:
    source = _seed_private_fixture_repo(tmp_path)
    dest = tmp_path / "gta-2050-blocked"
    denylist = tmp_path / "denylist.txt"
    denylist.write_text("green-transition-anything\n", encoding="utf-8")

    with pytest.raises(launch_public_repo.LaunchError, match="denylist match"):
        launch_public_repo.prepare(
            source_repo=source,
            dest=dest,
            ref="HEAD",
            denylist=denylist,
            allow_empty_denylist=False,
            run_tests=False,
        )

    assert not dest.exists()


def test_ruleset_payload_matches_dec017_without_solo_deadlock() -> None:
    payload = launch_public_repo.main_ruleset_payload()
    assert payload["enforcement"] == "active"
    assert payload["conditions"]["ref_name"]["include"] == ["refs/heads/main"]
    rule_types = {rule["type"] for rule in payload["rules"]}
    assert {"deletion", "non_fast_forward", "pull_request", "required_status_checks"} <= rule_types

    pr_rule = next(r for r in payload["rules"] if r["type"] == "pull_request")
    assert pr_rule["parameters"]["require_code_owner_review"] is False
    assert pr_rule["parameters"]["required_review_thread_resolution"] is True

    status_rule = next(r for r in payload["rules"] if r["type"] == "required_status_checks")
    contexts = {c["context"] for c in status_rule["parameters"]["required_status_checks"]}
    assert contexts == {"scan", "test", "lint"}


def test_configure_github_dry_run_prints_all_steps_without_calling_gh(
    capsys: pytest.CaptureFixture[str],
) -> None:
    rc = launch_public_repo.main(["configure-github", "--dry-run"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "/repos/TukuCorp/gta-2050/actions/permissions/workflow" in out
    assert "/repos/TukuCorp/gta-2050/environments/pypi" in out
    assert "/repos/TukuCorp/gta-2050/rulesets" in out
    assert "archive.softwareheritage.org/api/1/origin/save/git/url/" in out
