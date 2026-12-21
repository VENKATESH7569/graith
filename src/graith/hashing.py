"""SHA-256 of files and of bundle contents."""

from __future__ import annotations

import hashlib
from pathlib import Path

from graith import MANIFEST, SIGNATURES_DIR

#: Never part of a bundle: caches and editor or VCS leftovers.
IGNORED_PARTS = {"__pycache__", ".git", ".pytest_cache", ".ruff_cache", ".DS_Store"}
IGNORED_SUFFIXES = {".pyc", ".pyo"}


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_ignored(rel: str) -> bool:
    parts = rel.split("/")
    return any(p in IGNORED_PARTS for p in parts) or Path(rel).suffix in IGNORED_SUFFIXES


def bundle_files(root: str | Path) -> list[str]:
    """Every file under ``root`` that belongs to the bundle, as sorted POSIX
    paths, minus the manifest and ``signatures/`` (which are not hashed)."""
    root = Path(root)
    out = []
    for p in root.rglob("*"):
        if p.is_symlink():
            out.append(p.relative_to(root).as_posix())  # reported by verify as an error
            continue
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if rel == MANIFEST or rel.split("/")[0] == SIGNATURES_DIR or is_ignored(rel):
            continue
        out.append(rel)
    return sorted(out)


def hash_tree(root: str | Path) -> dict[str, str]:
    root = Path(root)
    return {rel: sha256_file(root / rel) for rel in bundle_files(root)}
