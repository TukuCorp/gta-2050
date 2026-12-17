"""T11: every Docker manifest and Dockerfile pins its images and R packages exactly."""

import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures"

DIGEST_REF_RE = re.compile(r"^[a-z0-9][^\s@]*@sha256:[0-9a-f]{64}$")
SYNTAX_RE = re.compile(r"^\s*#\s*syntax\s*=\s*(\S+)\s*$", re.IGNORECASE | re.MULTILINE)
FROM_RE = re.compile(r"^FROM\s+(?:--\S+\s+)*(\S+)(?:\s+AS\s+(\S+))?$", re.IGNORECASE)
SNAPSHOT_URL_RE = re.compile(
    r"https://(?:p3m\.dev|packagemanager\.posit\.co)/cran/"
    r"(?:__linux__/[a-z]+/)?\d{4}-\d{2}-\d{2}(?:/|\b)"
)
CRAN_URL_RE = re.compile(
    r"https?://[^\s\"']*(?:p3m\.dev|packagemanager\.posit\.co|"
    r"cran\.r-project\.org|cloud\.r-project\.org)[^\s\"']*"
)
R_INSTALL_RE = re.compile(
    r"\b(?:install\.packages|install_github|install_url|install_version|"
    r"install2\.r|installGithub\.r)\b|\bpak::"
)
CRAN_LOCK_RE = re.compile(r"^cran\s+([A-Za-z][A-Za-z0-9.]+)\s+(\d+(?:[.-]\d+)+)$")
GITHUB_LOCK_RE = re.compile(
    r"^github\s+([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)\s+([0-9a-f]{40})\s+(\d+(?:[.-]\d+)+)$"
)


def _logical_lines(text: str) -> list[str]:
    joined = re.sub(r"\\\r?\n", " ", text)
    return [s for line in joined.splitlines() if (s := line.strip()) and not s.startswith("#")]


def _dockerfiles() -> list[Path]:
    files = sorted((ROOT / "docker").glob("*/Dockerfile"))
    assert files, "expected at least one docker/*/Dockerfile"
    return files


def test_docker_manifests_pin_images_by_digest() -> None:
    manifests = sorted(ROOT.glob("adapters/*/adapter.yaml")) + sorted(
        FIXTURES.glob("*/adapter.yaml")
    )
    assert manifests
    for path in manifests:
        doc: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
        runtime = doc.get("runtime", {})
        if runtime.get("kind") == "docker":
            image = runtime.get("image", "")
            assert isinstance(image, str) and DIGEST_REF_RE.fullmatch(image), (
                f"{path.relative_to(ROOT)}: unpinned docker image {image!r}"
            )


def test_dockerfiles_pin_base_images_by_digest() -> None:
    for dockerfile in _dockerfiles():
        text = dockerfile.read_text(encoding="utf-8")
        rel = dockerfile.relative_to(ROOT)
        for ref in SYNTAX_RE.findall(text):
            assert DIGEST_REF_RE.fullmatch(ref), f"{rel}: unpinned # syntax={ref!r}"
        stages: set[str] = set()
        found_from = False
        for line in _logical_lines(text):
            if (match := FROM_RE.match(line)) is None:
                continue
            found_from = True
            ref, stage = match.group(1), match.group(2)
            if ref != "scratch" and ref not in stages:
                assert DIGEST_REF_RE.fullmatch(ref), f"{rel}: unpinned FROM {ref!r}"
            if stage is not None:
                stages.add(stage)
        assert found_from, f"{rel}: no FROM instruction found"


def test_dockerfiles_pin_every_r_package_install() -> None:
    for dockerfile in _dockerfiles():
        text = dockerfile.read_text(encoding="utf-8")
        rel = dockerfile.relative_to(ROOT)

        cran_urls = CRAN_URL_RE.findall(text)
        assert cran_urls, f"{rel}: missing dated CRAN snapshot URL"
        for url in cran_urls:
            assert SNAPSHOT_URL_RE.fullmatch(url.rstrip("/")), f"{rel}: undated CRAN URL {url!r}"

        install_lines = [line for line in _logical_lines(text) if R_INSTALL_RE.search(line)]
        assert len(install_lines) == 1, f"{rel}: expected one R install RUN, got {install_lines!r}"
        run = install_lines[0]
        assert run.upper().startswith("RUN ") and "packages.txt" in run, (
            f"{rel}: R installs must live in a RUN reading packages.txt"
        )
        assert sorted(R_INSTALL_RE.findall(run)) == ["install.packages", "install_url"], (
            f"{rel}: only one install.packages and one install_url allowed in the lock RUN"
        )
        assert not re.search(r"""install_url\s*\(\s*["']""", run), (
            f"{rel}: install_url must read its URL from packages.txt, not a literal"
        )
        assert "https://github.com/%s/archive/%s.tar.gz" in run, (
            f"{rel}: install_url must build its GitHub archive URL from packages.txt SHAs"
        )

        lock_file = dockerfile.parent / "packages.txt"
        assert lock_file.is_file(), f"{rel}: missing adjacent packages.txt lock file"
        entries = [
            s
            for line in lock_file.read_text(encoding="utf-8").splitlines()
            if (s := line.strip()) and not s.startswith("#")
        ]
        assert entries, f"{lock_file.relative_to(ROOT)}: no pinned R packages listed"
        for entry in entries:
            assert CRAN_LOCK_RE.fullmatch(entry) or GITHUB_LOCK_RE.fullmatch(entry), (
                f"{lock_file.relative_to(ROOT)}: invalid or unpinned package entry {entry!r}"
            )
