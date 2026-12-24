"""graith: package a robot skill as one versioned, verifiable bundle.

A bundle holds the policy payload, its target, the safety envelope (haud
rules), the evaluation receipts and a skill card, all pinned by SHA-256 in
``graith.toml``. See ``docs/spec.md`` for the format, ``graith --help`` for
the tools.
"""

__version__ = "0.2.0"

#: The format version this release reads and writes.
SPEC = "graith/0.1"
SPEC_VERSION = "0.1"
MANIFEST = "graith.toml"
SIGNATURES_DIR = "signatures"

from graith.bundle import Bundle, open_bundle  # noqa: E402

__all__ = ["Bundle", "MANIFEST", "SIGNATURES_DIR", "SPEC", "SPEC_VERSION", "__version__", "open_bundle"]
