"""Prepare the one-commit public gta-2050 export and configure GitHub after push.

Never adds Signed-off-by (DEC-017, DEC-024): Tung runs `git commit -s` himself to
certify the DCO before pushing `TukuCorp/gta-2050`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, cast

from scripts import check_author, scan_denylist

PUBLIC_REPO_DEFAULT = "TukuCorp/gta-2050"
PUBLIC_URL = "https://github.com/TukuCorp/gta-2050"
PRIVATE_URL_RE = re.compile(r"https://github\.com/TukuCorp/gta(?![\w-])")

URL_FILES = (
    "CITATION.cff",
    "mcpb/manifest.json",
    "hub/skills/wrap-climate-tool/SKILL.md",
    "docs/examples/mods/lcoe/adapter.yaml",
    "tests/conformance/fixtures/echo/adapter.yaml",
    "docker/gta-r-engines/Dockerfile",
    "tests/test_citation_metadata.py",
)

LAUNCH_TESTS = (
    "tests/test_citation_metadata.py",
    "tests/test_release_config.py",
    "tests/test_publish_workflow.py",
    "tests/test_readme.py",
    "tests/test_mcpb.py",
    "tests/test_launch_checklist.py",
)


class LaunchError(RuntimeError):
    """Raised when a pre-launch guardrail fails."""


def _run(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise LaunchError(f"command failed ({proc.returncode}): {' '.join(cmd)}\n{detail}")
    return proc


def _replace_exact(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise LaunchError(f"expected snippet not found in {path.name}: {old!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


def _apply_public_flips(dest: Path) -> None:
    _replace_exact(
        dest / "README.md",
        "https://github.com/TukuCorp/gta.git && cd gta",
        "https://github.com/TukuCorp/gta-2050.git && cd gta-2050",
    )
    for rel in URL_FILES:
        path = dest / rel
        text = path.read_text(encoding="utf-8")
        updated, count = PRIVATE_URL_RE.subn(PUBLIC_URL, text)
        if count == 0:
            raise LaunchError(f"no private repo URL found in {rel}")
        path.write_text(updated, encoding="utf-8", newline="\n")


def _check_author_identity(source_repo: Path) -> tuple[str, str]:
    name = _run(["git", "config", "user.name"], cwd=source_repo).stdout.strip()
    email = _run(["git", "config", "user.email"], cwd=source_repo).stdout.strip()
    if not check_author.NOREPLY.search(f"<{email}>"):
        raise LaunchError("source repo user.email must be a GitHub noreply address (DEC-026)")
    return name, email


def _default_denylist(source_repo: Path) -> Path:
    configured = os.environ.get("GTA_DENYLIST")
    if configured:
        return Path(configured)
    common = _run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=source_repo,
    ).stdout.strip()
    return Path(common).parent.parent / "gta-work" / "denylist.txt"


def _scan_exported_tree(dest: Path, pattern: re.Pattern[str]) -> list[str]:
    found: list[str] = []
    for path in sorted(dest.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(dest).as_posix()
        path_matches = pattern.search(scan_denylist.normalized(rel)) is not None
        label = "<hidden path>" if path_matches else rel
        if path_matches:
            found.append(f"{label}: file path matches a denylisted name")
        for line in scan_denylist.matching_lines(path, pattern):
            found.append(f"{label}:{line}: matches a denylisted name")
    return found


def prepare(
    *,
    source_repo: Path,
    dest: Path,
    ref: str = "HEAD",
    denylist: Path | None = None,
    allow_empty_denylist: bool = False,
    run_tests: bool = True,
) -> Path:
    """Export a clean one-commit working tree to `dest`, staged for `git commit -s`."""
    if dest.exists() and any(dest.iterdir()):
        raise LaunchError(f"destination already exists and is not empty: {dest}")

    author_name, author_email = _check_author_identity(source_repo)

    deny_path = denylist if denylist is not None else _default_denylist(source_repo)
    pattern = scan_denylist.compile_terms(deny_path) if deny_path.is_file() else None
    if pattern is None and not allow_empty_denylist:
        raise LaunchError(
            f"denylist at {deny_path} is missing or empty; populate gta-work/denylist.txt "
            "before public export (or pass --allow-empty-denylist for dry-run staging)"
        )

    created_dest = not dest.exists()
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
        zip_path = Path(tmp.name)
    try:
        _run(["git", "archive", "--format=zip", "-o", str(zip_path), ref], cwd=source_repo)
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(dest)

        _apply_public_flips(dest)

        if pattern is not None:
            found = _scan_exported_tree(dest, pattern)
            if found:
                raise LaunchError("denylist match in exported tree:\n" + "\n".join(found))

        if run_tests:
            _run([sys.executable, "-m", "pytest", *LAUNCH_TESTS, "-q"], cwd=dest)

        _run(["git", "init", "-b", "main"], cwd=dest)
        _run(["git", "config", "user.name", author_name], cwd=dest)
        _run(["git", "config", "user.email", author_email], cwd=dest)
        _run(["git", "add", "-A"], cwd=dest)
    except Exception:
        if created_dest and dest.exists():
            shutil.rmtree(dest, ignore_errors=True)
        raise
    finally:
        zip_path.unlink(missing_ok=True)
    return dest


def main_ruleset_payload() -> dict[str, Any]:
    """Return the GitHub branch ruleset payload for `main` (DEC-017, Q-007)."""
    return {
        "name": "Protect main",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["refs/heads/main"], "exclude": []}},
        "rules": [
            {"type": "deletion"},
            {"type": "non_fast_forward"},
            {"type": "required_linear_history"},
            {
                "type": "pull_request",
                "parameters": {
                    "dismiss_stale_reviews_on_push": True,
                    "require_code_owner_review": False,
                    "require_last_push_approval": False,
                    "required_approving_review_count": 0,
                    "required_review_thread_resolution": True,
                },
            },
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": False,
                    "required_status_checks": [
                        {"context": "scan"},
                        {"context": "test"},
                        {"context": "lint"},
                    ],
                },
            },
        ],
    }


def _gh_env(user: str) -> dict[str, str]:
    token = _run(["gh", "auth", "token", "--user", user]).stdout.strip()
    env = os.environ.copy()
    env["GH_TOKEN"] = token
    return env


def _save_software_heritage(repo: str, *, dry_run: bool) -> dict[str, Any]:
    origin = f"https://github.com/{repo}/"
    url = f"https://archive.softwareheritage.org/api/1/origin/save/git/url/{origin}"
    if dry_run:
        return {"dry_run": True, "url": url}
    req = urllib.request.Request(url, method="POST", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - fixed HTTPS host
            raw = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, ValueError) as exc:
        raise LaunchError(f"Software Heritage request failed: {exc}") from exc
    if not isinstance(raw, dict):
        raise LaunchError(f"unexpected Software Heritage response: {raw!r}")
    return cast(dict[str, Any], raw)


def configure_github(
    *,
    repo: str = PUBLIC_REPO_DEFAULT,
    reviewer: str = "tukumalu",
    dry_run: bool = False,
) -> None:
    """Configure Actions PR rights, pypi environment, main ruleset, security, and SWH archive."""
    env: dict[str, str] | None = None
    user_id = 0
    if not dry_run:
        env = _gh_env(reviewer)
        vis = _run(
            ["gh", "repo", "view", repo, "--json", "visibility", "-q", ".visibility"],
            env=env,
        ).stdout.strip()
        if vis.upper() != "PUBLIC":
            raise LaunchError(f"{repo} visibility is {vis!r}; must be PUBLIC before configuring")
        user_id = int(
            _run(["gh", "api", f"/users/{reviewer}", "-q", ".id"], env=env).stdout.strip()
        )

    steps: list[tuple[str, str, str, dict[str, Any]]] = [
        (
            "Enable Actions PR creation",
            "PUT",
            f"/repos/{repo}/actions/permissions/workflow",
            {"default_workflow_permissions": "read", "can_approve_pull_request_reviews": True},
        ),
        (
            "Create protected pypi environment",
            "PUT",
            f"/repos/{repo}/environments/pypi",
            {"reviewers": [{"type": "User", "id": user_id}]},
        ),
        (
            "Create main branch ruleset",
            "POST",
            f"/repos/{repo}/rulesets",
            main_ruleset_payload(),
        ),
        (
            "Enable secret scanning and push protection",
            "PATCH",
            f"/repos/{repo}",
            {
                "security_and_analysis": {
                    "secret_scanning": {"status": "enabled"},
                    "secret_scanning_push_protection": {"status": "enabled"},
                }
            },
        ),
    ]
    for label, method, endpoint, payload in steps:
        if dry_run:
            print(f"[dry-run] {label}: {method} {endpoint}")
            continue
        _run(
            ["gh", "api", "--method", method, endpoint, "--input", "-"],
            env=env,
            input_text=json.dumps(payload),
        )
        print(f"[ok] {label}")

    swh = _save_software_heritage(repo, dry_run=dry_run)
    print(f"[{'dry-run' if dry_run else 'ok'}] Software Heritage Save Code Now: {swh}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    prep = sub.add_parser("prepare", help="Export one-commit public tree staged for git commit -s")
    prep.add_argument("--dest", type=Path, required=True, help="Empty target folder for export")
    prep.add_argument("--ref", default="HEAD", help="Git ref to export (default: HEAD)")
    prep.add_argument("--denylist", type=Path, default=None, help="Override denylist file path")
    prep.add_argument(
        "--allow-empty-denylist",
        action="store_true",
        help="Allow staging when denylist has 0 names (do not push public until scanned)",
    )
    prep.add_argument("--skip-tests", action="store_true", help="Skip pytest on the exported tree")

    cfg = sub.add_parser("configure-github", help="Configure public repo rulesets, env, and SWH")
    cfg.add_argument("--repo", default=PUBLIC_REPO_DEFAULT)
    cfg.add_argument("--reviewer", default="tukumalu")
    cfg.add_argument("--dry-run", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            dest = prepare(
                source_repo=Path.cwd(),
                dest=args.dest.resolve(),
                ref=args.ref,
                denylist=args.denylist,
                allow_empty_denylist=args.allow_empty_denylist,
                run_tests=not args.skip_tests,
            )
            print(f"Staged public export at: {dest}")
            print("Next (human DCO sign-off + push):")
            print(f'  cd "{dest}"')
            print('  git commit -s -m "feat: initial public commit of gta-2050"')
            print("  gh repo create TukuCorp/gta-2050 --public --source . --remote origin --push")
        elif args.command == "configure-github":
            configure_github(repo=args.repo, reviewer=args.reviewer, dry_run=args.dry_run)
    except LaunchError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
