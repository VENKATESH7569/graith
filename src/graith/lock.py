"""``graith lock``: write the SHA-256 of every bundle file into ``[files]``.

``[files]`` must be the last table in ``graith.toml``; ``lock`` rewrites it
and leaves everything above it byte for byte.
"""

from __future__ import annotations

import re
from pathlib import Path

from graith import MANIFEST
from graith.hashing import hash_tree


class LockError(Exception):
    pass


def render_files(hashes: dict[str, str]) -> str:
    lines = ["[files]"]
    for rel, digest in sorted(hashes.items()):
        lines.append(f'"{rel}" = "{digest}"')
    return "\n".join(lines) + "\n"


def lock(root: str | Path) -> dict[str, str]:
    root = Path(root)
    mpath = root / MANIFEST
    text = mpath.read_text(encoding="utf-8")
    m = re.search(r"(?m)^\[files\]\s*$", text)
    hashes = hash_tree(root)
    if m is None:
        new = text.rstrip("\n") + "\n\n" + render_files(hashes)
    else:
        after = text[m.end():]
        if re.search(r"(?m)^\s*\[", after):
            raise LockError(f"{mpath}: [files] must be the last table so lock can rewrite it")
        new = text[: m.start()] + render_files(hashes)
    mpath.write_text(new, encoding="utf-8")
    return hashes
