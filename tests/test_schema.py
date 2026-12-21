from __future__ import annotations

import copy

from graith.bundle import open_bundle
from graith.manifest import schema_errors, semantic_errors


def test_valid_bundle_manifest(bundle_dir):
    m = open_bundle(bundle_dir).manifest
    assert schema_errors(m) == []
    assert semantic_errors(m) == []


def test_scaffold_is_schema_valid(tmp_path):
    from graith.scaffold import new

    root = new(tmp_path / "my-skill")
    m = open_bundle(root).manifest
    assert schema_errors(m) == []
    assert semantic_errors(m) == []


def _m(bundle_dir):
    return copy.deepcopy(open_bundle(bundle_dir).manifest)


def test_missing_required_field(bundle_dir):
    m = _m(bundle_dir)
    del m["summary"]
    assert any("summary" in e for e in schema_errors(m))


def test_bad_policy_kind_and_version(bundle_dir):
    m = _m(bundle_dir)
    m["policy"]["kind"] = "magic"
    m["version"] = "1.0"
    errs = schema_errors(m)
    assert any("policy" in e for e in errs)
    assert any(e.startswith("version") for e in errs)


def test_kind_specific_fields(bundle_dir):
    m = _m(bundle_dir)
    m["policy"] = {"kind": "llm-planner", "files": [], "endpoint": "http://127.0.0.1:8080/v1", "model": "x",
                   "prompt": "p.toml", "task_text": "unwrapped.describe", "action_index": "unwrapped.idx"}
    assert any("model_sha256" in e for e in schema_errors(m))
    m["policy"]["model_sha256"] = "a" * 64
    assert schema_errors(m) == []
    m["policy"]["entry"] = "x:y"  # a callable field on an llm-planner
    assert schema_errors(m)


def test_bad_hash_and_path(bundle_dir):
    m = _m(bundle_dir)
    m["files"]["CARD.md"] = "abc"
    m["files"]["../escape"] = "0" * 64
    errs = schema_errors(m)
    assert any("CARD.md" in e for e in errs)
    assert any("escape" in e for e in errs)


def test_semantic_checks(bundle_dir):
    m = _m(bundle_dir)
    m["evaluation"][0]["headline"] = "nope"
    m["evaluation"][0]["seeds"]["first"] = 200
    del m["files"]["CARD.md"]
    errs = semantic_errors(m)
    assert any("headline" in e for e in errs)
    assert any("seeds.first > seeds.last" in e for e in errs)
    assert any("CARD.md is referenced" in e for e in errs)


def test_required_shield_needs_rules(bundle_dir):
    m = _m(bundle_dir)
    m["safety"] = {"require_shield": True}
    assert any("no rules" in e for e in semantic_errors(m))
    m["safety"] = {"require_shield": False}
    assert any("safety.note" in e for e in semantic_errors(m))


def test_nondeterministic_needs_tolerance(bundle_dir):
    m = _m(bundle_dir)
    m["evaluation"][0]["deterministic"] = False
    assert any("tolerance" in e for e in semantic_errors(m))
