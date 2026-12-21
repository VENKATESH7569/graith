from __future__ import annotations

import json

import numpy as np
import pytest

from graith.bundle import open_bundle
from graith.cli import main
from graith.lock import lock
from graith.scan import scan


def test_scan_flags_callable_code(bundle_dir):
    f = scan(open_bundle(bundle_dir))
    assert any(x.level == "review" and x.check == "code" for x in f)
    assert not any(x.level == "high" for x in f)


def test_scan_flags_pickles(bundle_dir):
    (bundle_dir / "policy" / "model.pkl").write_bytes(b"\x80\x04K\x01.")
    np.savez(bundle_dir / "policy" / "objs.npz", a=np.array([{"x": 1}], dtype=object))
    np.savez(bundle_dir / "policy" / "plain.npz", w=np.zeros(3))
    lock(bundle_dir)
    f = scan(open_bundle(bundle_dir))
    highs = [x.message for x in f if x.level == "high"]
    assert any("model.pkl" in m for m in highs)
    assert any("objs.npz" in m for m in highs)
    assert not any("plain.npz" in m for m in highs)
    assert main(["scan", str(bundle_dir)]) == 1
    assert main(["run", str(bundle_dir), "--seed", "0"]) == 1  # refused without --force


def test_scan_llm_planner_offsite(bundle_dir):
    b = open_bundle(bundle_dir)
    b.manifest["policy"] = {"kind": "llm-planner", "files": [], "endpoint": "https://api.example.com/v1",
                            "model": "m", "model_sha256": "", "prompt": "p.toml"}
    f = scan(b)
    assert any(x.check == "model" and x.level == "high" for x in f)
    assert any(x.check == "network" and x.level == "review" for x in f)


def test_scan_unpinned_git_provider(bundle_dir):
    b = open_bundle(bundle_dir)
    b.manifest["target"]["provider"][0]["source"] = "git+https://github.com/example/pkg"
    assert any(x.check == "provider" and x.level == "high" for x in scan(b))


def test_sign_and_verify(bundle_dir, tmp_path, capsys):
    pytest.importorskip("cryptography")
    assert main(["keygen", str(tmp_path / "k")]) == 0
    assert main(["sign", str(bundle_dir), "--key", str(tmp_path / "k.key")]) == 0
    pub = str(tmp_path / "k.pub")
    assert main(["verify", str(bundle_dir), "--require-signature", "--pubkey", pub]) == 0
    other = tmp_path / "other"
    main(["keygen", str(other)])
    assert main(["verify", str(bundle_dir), "--require-signature", "--pubkey", str(other) + ".pub"]) == 1
    # changing any receipt changes the manifest hash, so the signature no longer applies
    p = bundle_dir / "receipts" / "line.json"
    rec = json.loads(p.read_text())
    rec["date"] = "2000-01-01"
    p.write_text(json.dumps(rec))
    lock(bundle_dir)
    capsys.readouterr()
    assert main(["verify", str(bundle_dir), "--pubkey", pub]) == 1
    assert "signs a different manifest" in capsys.readouterr().out


def test_index(bundle_dir, tmp_path):
    out = tmp_path / "idx"
    assert main(["index", str(bundle_dir.parent), "-o", str(out)]) == 0
    data = json.loads((out / "index.json").read_text())
    assert data["skills"][0]["name"] == "line-walker" and data["skills"][0]["verified"]
    md = (out / "INDEX.md").read_text()
    assert "| [line-walker](cards/line-walker.md) | `callable` |" in md
    assert (out / "cards" / "line-walker.md").read_text().startswith("# line-walker 0.1.0")


def test_card_and_skill_md(bundle_dir, capsys):
    assert main(["card", str(bundle_dir)]) == 0
    card = capsys.readouterr().out
    for heading in ("## What it does", "## Evidence", "## Limits", "## Safety envelope", "## Reproduce"):
        assert heading in card
    assert ":- at(3)." in card
    from graith.skillmd import parse_frontmatter

    fm = parse_frontmatter((bundle_dir / "SKILL.md").read_text())
    assert fm["name"] == "line-walker" and "Use when" in fm["description"]
    assert fm["metadata"]["graith-spec"] == "graith/0.1"
