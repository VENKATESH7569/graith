"""``graith pack``: a deterministic ``.graith`` archive.

Layout: a gzip-compressed POSIX ustar archive with one top-level folder,
``<name>-<version>/``, holding ``graith.toml``, every file in ``[files]``
and ``signatures/`` if present. Entries are sorted by path; owner, group and
modification time are zeroed; modes are 0644 (0755 for folders); the gzip
header has no file name and mtime 0. The same bundle therefore packs to the
same bytes on any machine with the same zlib, and always to the same tar
stream (whose SHA-256 ``pack`` also prints).
"""

from __future__ import annotations

import gzip
import hashlib
import io
import tarfile
from pathlib import Path, PurePosixPath

from graith import MANIFEST, SIGNATURES_DIR
from graith.bundle import Bundle


class PackError(Exception):
    pass


def _members(bundle: Bundle) -> list[str]:
    files = sorted(bundle.manifest.get("files", {}))
    for rel in files:
        if not (bundle.root / rel).is_file():
            raise PackError(f"{rel} is listed in [files] but missing; run graith lock or restore it")
    sig = bundle.root / SIGNATURES_DIR
    sigs = sorted(f"{SIGNATURES_DIR}/{p.name}" for p in sig.glob("*.json")) if sig.is_dir() else []
    return sorted([MANIFEST, *files, *sigs])


def _dirs(paths: list[str]) -> list[str]:
    out = set()
    for p in paths:
        parts = PurePosixPath(p).parts[:-1]
        for i in range(1, len(parts) + 1):
            out.add("/".join(parts[:i]))
    return sorted(out)


def tar_bytes(bundle: Bundle) -> bytes:
    top = f"{bundle.name}-{bundle.version}"
    files = _members(bundle)
    entries = [(d, None) for d in ["", *_dirs(files)]] + [(f, bundle.root / f) for f in files]
    entries.sort(key=lambda e: e[0])
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for rel, src in entries:
            name = top if rel == "" else f"{top}/{rel}"
            ti = tarfile.TarInfo(name)
            ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = 0, 0, 0, "", ""
            if src is None:
                ti.type, ti.mode = tarfile.DIRTYPE, 0o755
                tar.addfile(ti)
            else:
                data = src.read_bytes()
                ti.size, ti.mode = len(data), 0o644
                tar.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def pack(bundle: Bundle, out: str | Path | None = None) -> tuple[Path, str, str]:
    """Write the archive. Returns ``(path, archive_sha256, tar_sha256)``."""
    raw = tar_bytes(bundle)
    gz = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=gz, mtime=0, compresslevel=9) as g:
        g.write(raw)
    data = gz.getvalue()
    out = Path(out) if out else Path(f"{bundle.name}-{bundle.version}.graith")
    if out.is_dir():
        out = out / f"{bundle.name}-{bundle.version}.graith"
    out.write_bytes(data)
    return out, hashlib.sha256(data).hexdigest(), hashlib.sha256(raw).hexdigest()
