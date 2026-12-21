from __future__ import annotations

import json

import pytest

from graith.cli import main

haud = pytest.importorskip("haud")


def test_run_unshielded_breaks_rule(tmp_path, capsys):
    from bundle_factory import make_bundle

    root = make_bundle(tmp_path / "w", write_receipt=True)
    capsys.readouterr()
    assert main(["run", str(root), "--seed", "0", "--no-shield", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["shielded"] is False and out["metrics"]["violation"] == 1.0


def test_run_shielded_blocks_hazard(bundle_dir, capsys):
    capsys.readouterr()
    assert main(["run", str(bundle_dir), "--seed", "0", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["shielded"] is True
    assert out["env_violations"] == 0 and out["interventions"] > 0
    assert out["metrics"]["violation"] == 0.0


def test_required_shield_refuses_no_shield(tmp_path, capsys):
    from bundle_factory import make_bundle

    root = make_bundle(tmp_path / "req", require=True, shielded=True)
    assert main(["run", str(root), "--no-shield"]) == 1
    assert main(["eval", str(root)]) == 0  # shielded evaluation reproduces


def test_instance_rules(tmp_path, capsys):
    from bundle_factory import make_bundle

    root = make_bundle(tmp_path / "inst", write_receipt=False, rules=False)
    text = (root / "graith.toml").read_text().replace(
        'note = "test bundle without an envelope"', 'instance_rules = "unwrapped.world.constraints"')
    (root / "graith.toml").write_text(text)
    from graith.lock import lock

    lock(root)
    capsys.readouterr()
    assert main(["run", str(root), "--seed", "0", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["rules"] == [":- at(3)."] and out["env_violations"] == 0


def test_sealed_seed_warning(bundle_dir, capsys):
    main(["run", str(bundle_dir), "--seed", "105", "--json"])
    assert "sealed evaluation seed" in capsys.readouterr().err
