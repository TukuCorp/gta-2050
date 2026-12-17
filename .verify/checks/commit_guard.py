"""Drive real `git commit` calls through the working-tree pre-commit hooks in a throwaway clone.

Usage: python -I .verify/checks/commit_guard.py secret|content|message|no-leak|clean
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TERM = "Zephyrcorp"
# Assembled at run time so this file never holds a secret-shaped token.
TOKEN = "ghp_" + "".join(["q7Xm2Lp9Zt", "R4vKw8Nc1Y", "h6JdS3bFgU", "0TiAeP"])
GITLEAKS = "gitleaks"
DENYLIST_FILES = "denylist"
DENYLIST_MESSAGE = "denylist-commit-message"


def fail(message: str, output: str = "") -> None:
    shown = output.replace(TOKEN, "<token>")
    sys.exit(f"FAIL: {message}\n--- commit output ---\n{shown}")


class Clone:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.path = root / "clone"
        denylist = root / "denylist.txt"
        denylist.write_text(f"# synthetic\n{TERM}\n", encoding="utf-8")
        self.env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
        self.env["GTA_DENYLIST"] = str(denylist)
        local_bin = str(Path.home() / ".local" / "bin")
        self.env["PATH"] = local_bin + os.pathsep + self.env.get("PATH", "")
        self.git_ok("clone", "-q", "--no-hardlinks", str(REPO), str(self.path), cwd=root)
        for key, value in (("user.name", "Verify"), ("user.email", "verify@invalid"), ("commit.gpgsign", "false")):
            self.git_ok("config", key, value)
        shutil.copy2(REPO / ".pre-commit-config.yaml", self.path / ".pre-commit-config.yaml")
        shutil.copytree(
            REPO / "scripts",
            self.path / "scripts",
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        self.git_ok("add", ".pre-commit-config.yaml", "scripts")
        self.git_ok("commit", "-q", "--no-verify", "-m", "chore: baseline for verify")
        install = self.run("pre-commit", "install")
        if install.returncode != 0:
            fail("pre-commit install failed", install.stdout)
        for hook in ("pre-commit", "commit-msg"):
            if not (self.path / ".git" / "hooks" / hook).is_file():
                fail(f"{hook} hook was not installed", install.stdout)

    def run(self, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        program = shutil.which(args[0], path=self.env["PATH"]) or args[0]
        return subprocess.run(
            [program, *args[1:]],
            cwd=cwd or self.path,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def git_ok(self, *args: str, cwd: Path | None = None) -> str:
        result = self.run("git", *args, cwd=cwd)
        if result.returncode != 0:
            fail(f"setup step git {args[0]} failed", result.stdout)
        return result.stdout.strip()

    def stage(self, name: str, content: str) -> None:
        target = self.path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        self.git_ok("add", "--", name)

    def head(self) -> str:
        return self.git_ok("rev-parse", "HEAD")

    def commit(self, message: str) -> tuple[bool, str]:
        before = self.head()
        result = self.run("git", "commit", "-m", message)
        moved = self.head() != before
        if moved != (result.returncode == 0):
            fail(f"exit {result.returncode} disagrees with HEAD moved={moved}", result.stdout)
        return moved, result.stdout

    def reset_index(self) -> None:
        self.git_ok("reset", "-q", "--hard", "HEAD")
        self.git_ok("clean", "-qfd")


def assert_blocked(clone: Clone, message: str, hook_id: str) -> str:
    committed, output = clone.commit(message)
    if committed:
        fail(f"commit succeeded but hook {hook_id} should have blocked it", output)
    if f"- hook id: {hook_id}" not in output:
        fail(f"commit failed, but not because of hook {hook_id}", output)
    return output


def assert_committed(clone: Clone, message: str) -> str:
    committed, output = clone.commit(message)
    if not committed:
        fail("clean commit was blocked", output)
    return output


def assert_clean_control(clone: Clone) -> None:
    clone.stage("notes/control.txt", "nothing sensitive here\n")
    assert_committed(clone, "chore: positive control")


def check_secret(clone: Clone) -> str:
    assert_clean_control(clone)
    clone.stage("notes/leak.txt", f"token = {TOKEN}\n")
    assert_blocked(clone, "chore: add notes", GITLEAKS)
    return "secret commit blocked by gitleaks"


def check_content(clone: Clone) -> str:
    assert_clean_control(clone)
    clone.stage("notes/client.txt", f"clean line\nwork for {TERM} here\n")
    assert_blocked(clone, "chore: add notes", DENYLIST_FILES)
    return "denylisted content blocked by the file scan"


def check_message(clone: Clone) -> str:
    assert_clean_control(clone)
    clone.stage("notes/plain.txt", "nothing sensitive here\n")
    assert_blocked(clone, f"chore: prepare the {TERM} rollout", DENYLIST_MESSAGE)
    return "denylisted commit message blocked by the commit-msg scan"


def check_no_leak(clone: Clone) -> str:
    scenarios = [
        ("content", "notes/client.txt", f"work for {TERM} here\n", "chore: add notes", DENYLIST_FILES),
        ("uppercase content", "notes/upper.txt", f"work for {TERM.upper()} here\n", "chore: add notes", DENYLIST_FILES),
        ("message", "notes/plain.txt", "nothing sensitive here\n", f"chore: prepare the {TERM} rollout", DENYLIST_MESSAGE),
        ("path", f"notes/{TERM}-plan.txt", "nothing sensitive here\n", "chore: add notes", DENYLIST_FILES),
        ("path, name and secret on one line", f"notes/{TERM}-keys.txt", f"{TERM} token = {TOKEN}\n", "chore: add notes", GITLEAKS),
    ]
    for label, name, content, message, hook_id in scenarios:
        clone.stage(name, content)
        output = assert_blocked(clone, message, hook_id)
        if TERM.casefold() in output.casefold():
            fail(f"denylisted name appeared in the output for scenario: {label}", output)
        clone.reset_index()
    return f"name absent from output in {len(scenarios)} blocked commits"


def check_clean(clone: Clone) -> str:
    clone.stage("notes/clean.txt", "nothing sensitive here\n")
    before = clone.head()
    output = assert_committed(clone, "chore: add clean notes")
    if clone.head() == before:
        fail("HEAD did not advance after the clean commit", output)
    for hook_name in ("scan staged changes for secrets", "scan staged files for client names", "scan the commit message for client names"):
        line = next((row for row in output.splitlines() if row.startswith(hook_name)), "")
        if not line.endswith("Passed"):
            fail(f"hook did not report Passed: {hook_name}", output)
    return "clean commit succeeded with all three hooks Passed"


CHECKS = {
    "secret": check_secret,
    "content": check_content,
    "message": check_message,
    "no-leak": check_no_leak,
    "clean": check_clean,
}


def real_repo_state() -> tuple[str, str, str]:
    def read(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, encoding="utf-8", check=True).stdout

    return read("rev-parse", "HEAD"), read("symbolic-ref", "HEAD"), read("ls-files", "--stage")


def remove_tree(root: Path) -> None:
    for folder, _, files in os.walk(root):
        for name in files:
            os.chmod(Path(folder) / name, 0o600)
    shutil.rmtree(root, ignore_errors=True)


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in CHECKS:
        sys.exit(f"usage: commit_guard.py {'|'.join(CHECKS)}")
    before = real_repo_state()
    root = Path(tempfile.mkdtemp(prefix="gtaverify-"))
    try:
        print("OK:", CHECKS[sys.argv[1]](Clone(root)))
    finally:
        remove_tree(root)
    if real_repo_state() != before:
        sys.exit("FAIL: the real repo's HEAD, branch or index changed")


if __name__ == "__main__":
    main()
