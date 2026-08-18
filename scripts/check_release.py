#!/usr/bin/env python3
"""Validate GTM Server Recette release identity, scope, and repository hygiene."""

from __future__ import annotations

import argparse
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "gtm-server-recette"
REPOSITORY = f"https://github.com/haiqigeng/{PACKAGE}"
SEMVER = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
NORTH_STAR = (
    "Execute an expert GTM server-container recette using Server Preview against accepted "
    "tracking requirements. For every in-scope request and generated event, verify the exact "
    "incoming HTTP request, claiming Client, Event Data and transformations, resolved variables, "
    "expected server-tag configuration and firing behaviour, runtime parameters, outgoing vendor "
    "requests and responses, consent state, occurrence count, chronology and errors. Return "
    "immediate evidence-backed feedback per event and layer, omit nothing silently, and finish "
    "with a complete ordered status summary and validated workbook. Clearly limit every verdict "
    "to the server segment and never claim client-side or end-to-end correctness without "
    "corresponding evidence."
)
REQUIRED_FILES = (
    "SKILL.md",
    "LICENSE",
    "README.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "pyproject.toml",
    "agents/openai.yaml",
    "references/official-sources.md",
    "references/01-orientation/inputs-outputs.md",
    "references/02-execution/coverage-and-request-windows.md",
    "references/02-execution/operator-command-reference.md",
    "references/02-execution/server-preview-operations.md",
    "references/03-judgement/evidence-and-comparison.md",
    "references/03-judgement/schema-v1.md",
    "references/03-judgement/workbook-architecture.md",
    "scripts/server_recette.py",
    "scripts/server_recette_contract.py",
    "scripts/server_recette_report.py",
    "scripts/build_skill_package.py",
    "scripts/verify_release_artifact.py",
    "tests/test_pipeline.py",
    "tests/test_skill_integrity.py",
    ".github/workflows/ci.yml",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/config.yml",
)
FORBIDDEN_SUFFIXES = {".xlsx", ".xlsm", ".log", ".png", ".jpg", ".jpeg"}
FORBIDDEN_CODE_TERMS = (
    "dataLayer",
    "browser_network",
    "Tag Assistant",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag")
    return parser.parse_args()


def markdown_section(text: str, heading: str) -> str:
    match = re.search(
        rf"^## {re.escape(heading)}\s*$([\s\S]*?)(?=^## |\Z)",
        text,
        flags=re.MULTILINE,
    )
    return match.group(1) if match else ""


def release_identity(requested_tag: str | None, errors: list[str]) -> tuple[str, str]:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    if project.get("name") != PACKAGE:
        errors.append(f"project name must be {PACKAGE!r}")
    version = str(project.get("version", ""))
    if not SEMVER.fullmatch(version):
        errors.append("project version must use MAJOR.MINOR.PATCH")
    expected_tag = f"v{version}"
    if requested_tag and requested_tag != expected_tag:
        errors.append(f"tag {requested_tag!r} does not match {expected_tag!r}")
    return expected_tag, f"{PACKAGE}-{expected_tag}.zip"


def check_documents(expected_tag: str, archive_name: str, errors: list[str]) -> None:
    release_url = f"{REPOSITORY}/releases/tag/{expected_tag}"
    archive_url = f"{REPOSITORY}/releases/download/{expected_tag}/{archive_name}"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if not readme.startswith("# GTM Server Recette\n"):
        errors.append("README.md must use the GTM Server Recette identity")
    current = markdown_section(readme, "Current release")
    for required in (expected_tag, release_url, archive_name, archive_url):
        if required not in current:
            errors.append(f"README.md Current release is missing {required!r}")

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    newest = re.search(r"^## \[(v\d+\.\d+\.\d+)\]", changelog, flags=re.MULTILINE)
    if not newest or newest.group(1) != expected_tag:
        errors.append(f"CHANGELOG.md newest release must be {expected_tag}")
    if release_url not in changelog:
        errors.append(f"CHANGELOG.md must link {release_url}")

    contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    version = expected_tag.removeprefix("v")
    for required in (f"`{version}`", f"`{expected_tag}`", f"`{archive_name}`"):
        if required not in contributing:
            errors.append(f"CONTRIBUTING.md is missing {required!r}")

    security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    for required in (expected_tag, release_url):
        if required not in security:
            errors.append(f"SECURITY.md is missing {required!r}")

    bug = (ROOT / ".github/ISSUE_TEMPLATE/bug_report.yml").read_text(encoding="utf-8")
    if bug.count(expected_tag) < 2:
        errors.append("bug report must use the current release in example and placeholder")


def check_skill(errors: list[str]) -> None:
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    normalized = " ".join(skill.replace(">", " ").split())
    if not re.search(r"^name:\s*gtm-server-recette$", skill, flags=re.MULTILINE):
        errors.append("SKILL.md has an invalid skill name")
    if not skill.startswith("---\nname: gtm-server-recette\n"):
        errors.append("SKILL.md frontmatter identity is not canonical")
    if "# GTM Server Recette" not in skill:
        errors.append("SKILL.md title is not canonical")
    if NORTH_STAR not in normalized:
        errors.append("SKILL.md does not contain the exact approved North Star")
    combined_contract = (
        normalized
        + " "
        + " ".join(
            path.read_text(encoding="utf-8").replace("\n", " ")
            for path in (ROOT / "references").rglob("*.md")
        )
    )
    for required in (
        "server segment certified",
        "21 canonical layers",
        "11 sublayers",
        "server_container_preview_only",
    ):
        if required not in combined_contract:
            errors.append(f"server certification contract is missing {required!r}")
    if len(skill.splitlines()) > 350:
        errors.append("SKILL.md exceeds the 350-line progressive-disclosure budget")

    metadata = (ROOT / "agents/openai.yaml").read_text(encoding="utf-8")
    if 'display_name: "GTM Server Recette"' not in metadata:
        errors.append("agents/openai.yaml display name is invalid")
    if "$gtm-server-recette" not in metadata:
        errors.append("agents/openai.yaml default prompt must invoke $gtm-server-recette")


def check_tree(errors: list[str]) -> None:
    for relative in REQUIRED_FILES:
        if not (ROOT / relative).is_file():
            errors.append(f"missing required repository file: {relative}")
    for path in (path for path in ROOT.rglob("*") if path.is_file()):
        relative = path.relative_to(ROOT)
        if any(part in {".git", "dist", "__pycache__", ".ruff_cache"} for part in relative.parts):
            continue
        if path.suffix.lower() in FORBIDDEN_SUFFIXES:
            errors.append(f"release tree contains forbidden artifact: {relative}")

    code = "\n".join(
        path.read_text(encoding="utf-8")
        for directory in (ROOT / "scripts", ROOT / "tests")
        for path in directory.rglob("*.py")
        if path.name not in {"check_release.py", "test_skill_integrity.py"}
    )
    for term in FORBIDDEN_CODE_TERMS:
        if term in code:
            errors.append(f"server executable surface contains client-only term {term!r}")

    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    for required in (
        "python -m unittest discover -s tests -v",
        "scripts/check_release.py",
        "Extract and test packaged skill",
        "artifact-install/gtm-server-recette",
    ):
        if required not in workflow:
            errors.append(f"CI is missing release gate {required!r}")


def main() -> int:
    args = parse_args()
    errors: list[str] = []
    expected_tag, archive_name = release_identity(args.tag, errors)
    check_documents(expected_tag, archive_name, errors)
    check_skill(errors)
    check_tree(errors)
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Release checks passed for {expected_tag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
