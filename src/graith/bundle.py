"""Open a bundle: a directory with ``graith.toml``, or a ``.graith`` archive."""

from __future__ import annotations

import atexit
import shutil
import tarfile
import tempfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    import tomli as tomllib

from graith import MANIFEST


class BundleError(Exception):
    """The bundle cannot be opened or read."""


@dataclass
class Bundle:
    root: Path
    manifest: dict[str, Any]
    manifest_bytes: bytes
    archive: Path | None = None
    _tmp: str | None = field(default=None, repr=False)

    @property
    def name(self) -> str:
        return str(self.manifest.get("name", "?"))

    @property
    def version(self) -> str:
        return str(self.manifest.get("version", "?"))

    @property
    def label(self) -> str:
        return f"{self.name} {self.version}"

    def path(self, rel: str) -> Path:
        """Absolute path of a bundle-relative path, refusing escapes."""
        p = PurePosixPath(rel)
        if p.is_absolute() or ".." in p.parts:
            raise BundleError(f"path escapes the bundle: {rel!r}")
        return self.root / p

    def evaluations(self) -> list[dict[str, Any]]:
        return list(self.manifest.get("evaluation", []))

    def evaluation(self, eval_id: str) -> dict[str, Any]:
        for ev in self.evaluations():
            if ev.get("id") == eval_id:
                return ev
        known = [e.get("id") for e in self.evaluations()]
        raise BundleError(f"no evaluation {eval_id!r} in {self.label}; known: {known}")

    def close(self) -> None:
        if self._tmp:
            shutil.rmtree(self._tmp, ignore_errors=True)
            self._tmp = None


def load_manifest(path: Path) -> tuple[dict[str, Any], bytes]:
    data = path.read_bytes()
    try:
        return tomllib.loads(data.decode("utf-8")), data
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise BundleError(f"{path}: not valid TOML: {e}") from e


def _safe_members(tar: tarfile.TarFile) -> list[tarfile.TarInfo]:
    members = tar.getmembers()
    if not members:
        raise BundleError("empty archive")
    tops = set()
    for m in members:
        p = PurePosixPath(m.name)
        if p.is_absolute() or ".." in p.parts:
            raise BundleError(f"unsafe path in archive: {m.name!r}")
        if not (m.isfile() or m.isdir()):
            raise BundleError(f"archive member is not a regular file or folder: {m.name!r}")
        tops.add(p.parts[0])
    if len(tops) != 1:
        raise BundleError(f"archive must have exactly one top-level folder, found {sorted(tops)}")
    return members


def open_bundle(path: str | Path) -> Bundle:
    """Open a bundle folder, a ``graith.toml`` inside one, or a ``.graith`` archive.

    Archives are unpacked into a private temporary folder that is removed at
    exit (or by :meth:`Bundle.close`).
    """
    path = Path(path)
    if path.is_file() and path.name == MANIFEST:
        path = path.parent
    if path.is_dir():
        mpath = path / MANIFEST
        if not mpath.is_file():
            raise BundleError(f"{path}: no {MANIFEST}")
        manifest, raw = load_manifest(mpath)
        return Bundle(root=path.resolve(), manifest=manifest, manifest_bytes=raw)
    if path.is_file():
        tmp = tempfile.mkdtemp(prefix="graith-")
        atexit.register(shutil.rmtree, tmp, True)
        try:
            with tarfile.open(path, "r:gz") as tar:
                members = _safe_members(tar)
                kw = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
                tar.extractall(tmp, members=members, **kw)  # noqa: S202 - members checked above
        except (tarfile.TarError, OSError, EOFError) as e:
            raise BundleError(f"{path}: not a readable .graith archive: {e}") from e
        top = Path(tmp) / PurePosixPath(members[0].name).parts[0]
        mpath = top / MANIFEST
        if not mpath.is_file():
            raise BundleError(f"{path}: archive has no {MANIFEST} in its top folder")
        manifest, raw = load_manifest(mpath)
        return Bundle(root=top, manifest=manifest, manifest_bytes=raw, archive=path.resolve(), _tmp=tmp)
    raise BundleError(f"{path}: no such bundle")


def find_bundles(folder: str | Path) -> list[Path]:
    """Bundle folders (with a graith.toml) and .graith archives directly in
    ``folder`` or one level down, sorted."""
    folder = Path(folder)
    found = []
    for p in sorted(folder.iterdir()):
        if p.is_dir() and (p / MANIFEST).is_file():
            found.append(p)
        elif p.is_file() and p.suffix == ".graith":
            found.append(p)
    return found
