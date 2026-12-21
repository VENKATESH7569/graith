from __future__ import annotations

import json

from graith.lock import lock
from graith.verify import verify_path


def _errors(path):
    rep = verify_path(path)
    return rep, [f.check + ": " + f.message for f in rep.errors]


def test_complete_bundle_verifies(bundle_dir):
    rep, errs = _errors(bundle_dir)
    assert rep.passed, rep.render()


def test_tampered_file(bundle_dir):
    p = bundle_dir / "policy" / "walker.py"
    p.write_text(p.read_text() + "\n# changed\n")
    rep, errs = _errors(bundle_dir)
    assert not rep.passed
    assert any("walker.py: sha256 does not match" in e for e in errs)


def test_unlisted_file(bundle_dir):
    (bundle_dir / "policy" / "extra.py").write_text("x = 1\n")
    rep, errs = _errors(bundle_dir)
    assert any("extra.py is in the bundle but not in [files]" in e for e in errs)


def test_missing_receipt(bundle_dir):
    (bundle_dir / "receipts" / "line.json").unlink()
    rep, errs = _errors(bundle_dir)
    assert any("receipt receipts/line.json is missing" in e for e in errs)
    lock(bundle_dir)  # even with consistent hashes, the declared receipt is missing
    rep, errs = _errors(bundle_dir)
    assert not rep.passed
    assert any("is referenced but has no hash" in e or "is missing" in e for e in errs)


def test_receipt_number_edited(bundle_dir):
    p = bundle_dir / "receipts" / "line.json"
    rec = json.loads(p.read_text())
    rec["metrics"]["return"]["mean"] += 1.0  # someone improves the headline
    p.write_text(json.dumps(rec))
    lock(bundle_dir)  # and re-hashes, so only the receipt check can catch it
    rep, errs = _errors(bundle_dir)
    assert any("does not match its episodes" in e for e in errs)


def test_receipt_missing_seed(bundle_dir):
    p = bundle_dir / "receipts" / "line.json"
    rec = json.loads(p.read_text())
    rec["episodes"] = rec["episodes"][:-1]
    p.write_text(json.dumps(rec))
    lock(bundle_dir)
    rep, errs = _errors(bundle_dir)
    assert any("do not cover seeds" in e for e in errs)


def test_receipt_for_other_payload(bundle_dir):
    p = bundle_dir / "receipts" / "line.json"
    rec = json.loads(p.read_text())
    rec["payload_sha256"]["policy/walker.py"] = "f" * 64
    p.write_text(json.dumps(rec))
    lock(bundle_dir)
    rep, errs = _errors(bundle_dir)
    assert any("different policy/walker.py" in e for e in errs)


def test_bad_rules(bundle_dir):
    (bundle_dir / "safety" / "rules.lp").write_text(":- at(3)\n:- at(X), not near(Y).\n")
    lock(bundle_dir)
    rep, errs = _errors(bundle_dir)
    assert not rep.passed
    assert any(e.startswith("rules:") for e in errs)


def test_card_needs_limits(bundle_dir):
    (bundle_dir / "CARD.md").write_text("# x\n\n## What it does\n\nThings.\n")
    lock(bundle_dir)
    rep, errs = _errors(bundle_dir)
    assert any("Limits" in e for e in errs)


def test_skill_md_must_match(bundle_dir):
    text = (bundle_dir / "SKILL.md").read_text().replace("name: line-walker", "name: other")
    (bundle_dir / "SKILL.md").write_text(text)
    lock(bundle_dir)
    rep, errs = _errors(bundle_dir)
    assert any("frontmatter name" in e for e in errs)


def test_not_a_bundle(tmp_path):
    rep, errs = _errors(tmp_path)
    assert not rep.passed and "no graith.toml" in errs[0]
