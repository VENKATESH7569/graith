from __future__ import annotations

import io
import tarfile

import pytest

from graith.bundle import BundleError, open_bundle
from graith.hashing import hash_tree, sha256_bytes, sha256_file
from graith.lock import LockError, lock
from graith.pack import pack
from graith.verify import verify_path


def test_sha256(tmp_path):
    p = tmp_path / "x"
    p.write_bytes(b"graith")
    assert sha256_file(p) == sha256_bytes(b"graith")
    assert sha256_bytes(b"") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


def test_hash_tree_skips_manifest_signatures_and_caches(bundle_dir):
    (bundle_dir / "signatures").mkdir()
    (bundle_dir / "signatures" / "k.json").write_text("{}")
    (bundle_dir / "policy" / "__pycache__").mkdir(exist_ok=True)
    (bundle_dir / "policy" / "__pycache__" / "x.pyc").write_bytes(b"0")
    tree = hash_tree(bundle_dir)
    assert "graith.toml" not in tree
    assert not any(k.startswith("signatures/") or "__pycache__" in k for k in tree)
    assert "policy/walker.py" in tree


def test_lock_matches_manifest(bundle_dir):
    files = open_bundle(bundle_dir).manifest["files"]
    assert files == hash_tree(bundle_dir)


def test_lock_refuses_files_not_last(tmp_path, bundle_dir):
    text = (bundle_dir / "graith.toml").read_text()
    (bundle_dir / "graith.toml").write_text(text + '\n[extra]\nx = 1\n')
    with pytest.raises(LockError):
        lock(bundle_dir)


def test_pack_is_deterministic(bundle_dir, tmp_path):
    b = open_bundle(bundle_dir)
    a1, d1, t1 = pack(b, tmp_path / "a.graith")
    # touch every file: mtimes must not matter
    for p in bundle_dir.rglob("*"):
        if p.is_file():
            p.touch()
    a2, d2, t2 = pack(open_bundle(bundle_dir), tmp_path / "b.graith")
    assert a1.read_bytes() == a2.read_bytes()
    assert (d1, t1) == (d2, t2)


def test_pack_layout_and_roundtrip(bundle_dir, tmp_path):
    out, _, _ = pack(open_bundle(bundle_dir), tmp_path)
    assert out.name == "line-walker-0.1.0.graith"
    with tarfile.open(out, "r:gz") as tar:
        names = tar.getnames()
        assert names == sorted(names)
        assert all(n.startswith("line-walker-0.1.0") for n in names)
        assert all(m.mtime == 0 and m.uid == 0 for m in tar.getmembers())
    rep = verify_path(out)
    assert rep.passed, rep.render()


def test_archive_with_escaping_path_is_refused(tmp_path):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        ti = tarfile.TarInfo("../evil.txt")
        ti.size = 1
        tar.addfile(ti, io.BytesIO(b"x"))
    p = tmp_path / "evil.graith"
    p.write_bytes(buf.getvalue())
    with pytest.raises(BundleError):
        open_bundle(p)
