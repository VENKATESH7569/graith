"""Signed bundles: Ed25519, offline.

A signature covers the manifest's SHA-256. The manifest pins every file in
the bundle (payload, rules, receipts, card) by SHA-256, so one signature
binds the receipts to the exact policy and rules they were measured with:
change a number in a receipt and its hash, the manifest and the signature
all stop matching.

Signatures live in ``signatures/<key-id>.json`` (not hashed, so a bundle can
be signed by several parties). ``graith verify --pubkey`` says which of them
come from keys you trust. Key distribution and keyless signing (sigstore)
are not solved here; see the roadmap.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path

from graith import SIGNATURES_DIR
from graith.bundle import Bundle
from graith.hashing import sha256_bytes
from graith.manifest import Report

SIG_VERSION = "0.1"


class SigningUnavailable(RuntimeError):
    pass


def _crypto():
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
    except ImportError as e:  # pragma: no cover - exercised without the extra
        raise SigningUnavailable("signing needs the 'cryptography' package: pip install 'graith[sign]'") from e
    return serialization, Ed25519PrivateKey, Ed25519PublicKey


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def key_id(public_raw: bytes) -> str:
    return hashlib.sha256(public_raw).hexdigest()[:16]


def keygen(prefix: str | Path) -> tuple[Path, Path]:
    """Write ``PREFIX.key`` (private, PEM, mode 600) and ``PREFIX.pub`` (base64)."""
    serialization, Priv, _ = _crypto()
    sk = Priv.generate()
    prefix = Path(prefix)
    priv = sk.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption())
    pub = sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    kpath, ppath = prefix.with_suffix(".key"), prefix.with_suffix(".pub")
    fd = os.open(kpath, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(priv)
    ppath.write_text(base64.b64encode(pub).decode() + "\n")
    return kpath, ppath


def _load_private(path: str | Path):
    serialization, Priv, _ = _crypto()
    sk = serialization.load_pem_private_key(Path(path).read_bytes(), password=None)
    if not isinstance(sk, Priv):
        raise ValueError(f"{path} is not an Ed25519 private key")
    return sk


def statement(bundle: Bundle) -> dict:
    return {"graith_signature": SIG_VERSION, "skill": bundle.name, "version": bundle.version,
            "manifest_sha256": sha256_bytes(bundle.manifest_bytes)}


def sign(bundle: Bundle, private_key: str | Path) -> Path:
    serialization, _, _ = _crypto()
    sk = _load_private(private_key)
    pub = sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    st = statement(bundle)
    sig = sk.sign(canonical(st))
    doc = {"statement": st, "key_id": key_id(pub), "public_key": base64.b64encode(pub).decode(),
           "signature": base64.b64encode(sig).decode()}
    d = bundle.root / SIGNATURES_DIR
    d.mkdir(exist_ok=True)
    out = d / f"{key_id(pub)}.json"
    out.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
    return out


def _read_pub(s: str) -> bytes:
    p = Path(s)
    text = p.read_text().strip() if p.is_file() else s.strip()
    return base64.b64decode(text)


def verify_signatures(bundle: Bundle, rep: Report, pubkeys: list[str], require: bool) -> None:
    d = bundle.root / SIGNATURES_DIR
    sigs = sorted(d.glob("*.json")) if d.is_dir() else []
    if not sigs:
        if require:
            rep.error("signature", "no signature, and --require-signature was given")
        else:
            rep.note("signature", "unsigned (graith sign adds an Ed25519 signature)")
        return
    try:
        _, _, Pub = _crypto()
    except SigningUnavailable as e:
        (rep.error if require else rep.warn)("signature", f"{len(sigs)} signature(s) present but not checked: {e}")
        return
    trusted = {base64.b64encode(_read_pub(k)).decode() for k in pubkeys}
    good_trusted = 0
    want = statement(bundle)
    for sp in sigs:
        rel = f"{SIGNATURES_DIR}/{sp.name}"
        try:
            doc = json.loads(sp.read_text())
            pub = base64.b64decode(doc["public_key"])
            Pub.from_public_bytes(pub).verify(base64.b64decode(doc["signature"]), canonical(doc["statement"]))
        except Exception as e:  # any parse or verification failure is a bad signature
            rep.error("signature", f"{rel}: invalid signature ({type(e).__name__})")
            continue
        if doc["statement"] != want:
            rep.error("signature", f"{rel}: signs a different manifest (sha256 "
                                   f"{doc['statement'].get('manifest_sha256', '?')[:12]}…)")
            continue
        if doc["public_key"] in trusted:
            good_trusted += 1
            rep.ok("signature", f"{rel}: valid, from trusted key {doc['key_id']}")
        else:
            rep.note("signature", f"{rel}: valid, from key {doc['key_id']} (not in --pubkey, so not trusted)")
    if require and not good_trusted:
        rep.error("signature", "no valid signature from a trusted key (--pubkey)")
