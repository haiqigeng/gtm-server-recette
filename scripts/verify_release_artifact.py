#!/usr/bin/env python3
"""Verify a GTM Server Recette archive and optional clean installation."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Any
from zipfile import ZipFile

ROOT_PREFIX = PurePosixPath("gtm-server-recette")
MANIFEST_PATH = (ROOT_PREFIX / "RELEASE-MANIFEST.json").as_posix()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--installed-skill", type=Path)
    return parser.parse_args()


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def verify_archive(path: Path) -> dict[str, Any]:
    with ZipFile(path) as archive:
        names = [name for name in archive.namelist() if not name.endswith("/")]
        if MANIFEST_PATH not in names:
            raise ValueError("Release archive has no RELEASE-MANIFEST.json")
        for name in names:
            posix = PurePosixPath(name)
            if posix.is_absolute() or ".." in posix.parts or posix.parts[:1] != ROOT_PREFIX.parts:
                raise ValueError(f"Unsafe or unexpected archive path: {name}")

        manifest = json.loads(archive.read(MANIFEST_PATH))
        if not isinstance(manifest, dict) or manifest.get("manifest_version") != 1:
            raise ValueError("Release manifest is missing or unsupported")
        if manifest.get("package") != ROOT_PREFIX.name:
            raise ValueError("Release manifest package identity is invalid")
        files = manifest.get("files")
        if not isinstance(files, dict) or not files:
            raise ValueError("Release manifest files map is empty")

        actual = {
            PurePosixPath(name).relative_to(ROOT_PREFIX).as_posix()
            for name in names
            if name != MANIFEST_PATH
        }
        if actual != set(files):
            raise ValueError("Release archive contents differ from the manifest file set")
        for relative, expected in files.items():
            actual_hash = digest(archive.read((ROOT_PREFIX / relative).as_posix()))
            if actual_hash != expected:
                raise ValueError(f"Release file hash mismatch: {relative}")
        tree_digest = hashlib.sha256(
            "".join(f"{name}\0{files[name]}\n" for name in sorted(files)).encode()
        ).hexdigest()
        if manifest.get("source_tree_sha256") != tree_digest:
            raise ValueError("Release source-tree digest does not reconcile")
        return manifest


def verify_install(manifest: dict[str, Any], installed: Path) -> None:
    files = manifest["files"]
    actual = {
        path.relative_to(installed).as_posix()
        for path in installed.rglob("*")
        if path.is_file() and path.name != "RELEASE-MANIFEST.json"
    }
    missing = sorted(set(files) - actual)
    extra = sorted(actual - set(files))
    mismatched = sorted(
        relative
        for relative, expected in files.items()
        if relative in actual and digest((installed / relative).read_bytes()) != expected
    )
    if missing or extra or mismatched:
        details = []
        if missing:
            details.append("missing: " + ", ".join(missing[:10]))
        if extra:
            details.append("extra: " + ", ".join(extra[:10]))
        if mismatched:
            details.append("hash mismatch: " + ", ".join(mismatched[:10]))
        raise ValueError("Installed skill differs from release (" + "; ".join(details) + ")")


def main() -> int:
    args = parse_args()
    try:
        manifest = verify_archive(args.archive)
        if args.installed_skill:
            verify_install(manifest, args.installed_skill)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise SystemExit(str(exc)) from exc
    print(
        json.dumps(
            {
                "verified": True,
                "release": manifest.get("release"),
                "source_tree_sha256": manifest.get("source_tree_sha256"),
                "installed_skill_verified": bool(args.installed_skill),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
