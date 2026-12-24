"""haud run reports carried with a shielded evaluation (shield_report)."""

from __future__ import annotations

import json

import pytest

from graith.cli import main
from graith.lock import lock
from graith.manifest import semantic_errors
from graith.shield_report import format_problems
from graith.verify import verify_path

REPORT = "receipts/line.haud.json"


def _minimal():
    ep = {"seed": 1, "steps": 2, "interventions": 1, "blocked": 0, "traps": 0, "violations": 0,
          "env_violations": 0, "unknown_states": 0, "return": 1.0, "terminated": True, "truncated": False}
    return {"haud_report": "0.1", "run": "r", "shield": {"on_unsafe": "replace", "fallback": "first_safe"},
            "rules": [{"id": "R1", "asp": ":- at(3).", "source": ":- at(3)."}], "seeds": [1],
            "totals": {"episodes": 1, **{k: ep[k] for k in ("steps", "interventions", "blocked", "traps",
                                                            "violations", "env_violations", "unknown_states")}},
            "per_rule": {"R1": {"blocked": 0, "violated": 0}}, "episodes": [ep]}


def test_format_checks_follow_haud():
    assert format_problems(_minimal()) == []
    bad = _minimal()
    bad["totals"]["interventions"] = 5
    bad["per_rule"]["R9"] = {"blocked": 1, "violated": 0}
    del bad["shield"]
    probs = format_problems(bad)
    assert "missing shield" in probs and "totals.interventions must equal the sum over episodes" in probs
    assert any("R9" in p for p in probs)
    assert format_problems({"haud_report": "9"})[0] == 'haud_report must be "0.1"'
    try:
        from haud.report import validate
    except ImportError:
        return
    validate(_minimal())  # the same report passes haud's own check
    with pytest.raises(ValueError):
        validate(bad)


def test_shield_report_needs_a_shielded_evaluation():
    m = {"graith": "0.1", "evaluation": [{"id": "e", "results": "r.json", "shield_report": "r.haud.json",
                                          "shielded": False, "metrics": [], "headline": None, "deterministic": True}],
         "files": {"r.json": "0", "r.haud.json": "0"}, "safety": {"note": "x"}}
    assert "evaluation e: shield_report needs shielded = true" in semantic_errors(m)
    m["files"] = {"r.json": "0"}
    assert "r.haud.json is referenced but has no hash in [files]" in semantic_errors(m)


# The rest records real reports, which needs haud (installed in CI on Python 3.12).

@pytest.fixture
def shielded_bundle(tmp_path):
    pytest.importorskip("haud.report")
    from bundle_factory import make_bundle

    return make_bundle(tmp_path / "shielded", shielded=True, shield_report=True)


def _edit(root, fn):
    p = root / REPORT
    rep = json.loads(p.read_text())
    fn(rep)
    p.write_text(json.dumps(rep))
    lock(root)


def _errors(root):
    return [f.message for f in verify_path(root).errors]


def test_eval_write_records_a_report_that_verifies(shielded_bundle, capsys):
    rep = json.loads((shielded_bundle / REPORT).read_text())
    assert rep["haud_report"] == "0.1" and rep["seeds"] == list(range(100, 110))
    assert rep["rules"] == [{"id": "R1", "asp": ":- at(3).", "source": ":- at(3)."}]
    assert rep["totals"]["episodes"] == 10 and rep["totals"]["env_violations"] == 0
    assert rep["totals"]["interventions"] > 0  # the walker is stopped before the hazard
    r = verify_path(shielded_bundle)
    assert r.passed, r.render()
    assert any(f.check == "shield_report" and f.level == "ok" for f in r.findings)
    capsys.readouterr()
    assert main(["eval", str(shielded_bundle)]) == 0
    out = capsys.readouterr().out
    assert "shield report REPRODUCED" in out and "=> REPRODUCED" in out


def test_verify_names_a_rule_mismatch(shielded_bundle):
    def swap(rep):
        rep["rules"][0].update(asp=":- at(4).", source=":- at(4).")

    _edit(shielded_bundle, swap)
    errs = _errors(shielded_bundle)
    assert any("rules in the safety envelope but not in the shield report: [':- at(3).']" in e for e in errs)
    assert any("rules in the shield report but not in the safety envelope: ['R1']" in e for e in errs)


def test_verify_names_a_seed_mismatch(shielded_bundle):
    def shift(rep):
        rep["seeds"][0] = 99
        rep["episodes"][0]["seed"] = 99

    _edit(shielded_bundle, shift)
    errs = _errors(shielded_bundle)
    assert any("seeds do not match the evaluation's 100-109 (missing [100], extra [99])" in e for e in errs)


def test_verify_names_a_shield_mode_mismatch_and_a_bad_format(shielded_bundle):
    _edit(shielded_bundle, lambda rep: rep["shield"].update(on_unsafe="block"))
    assert any("on_unsafe='block'" in e for e in _errors(shielded_bundle))
    _edit(shielded_bundle, lambda rep: rep["totals"].update(violations=3))
    assert any("not a valid haud/report-0.1 report" in e for e in _errors(shielded_bundle))
    (shielded_bundle / REPORT).unlink()
    lock(shielded_bundle)
    assert any("shield report receipts/line.haud.json is missing" in e for e in _errors(shielded_bundle))


def test_eval_catches_edited_totals(shielded_bundle, capsys):
    def more(rep):
        rep["episodes"][0]["interventions"] += 1
        rep["totals"]["interventions"] += 1

    _edit(shielded_bundle, more)
    assert verify_path(shielded_bundle).passed  # still a well-formed report for these seeds
    capsys.readouterr()
    assert main(["eval", str(shielded_bundle), "--json"]) == 1
    (res,) = json.loads(capsys.readouterr().out)
    assert res["status"] == "different" and res["shield_report"]["differing"] == ["interventions"]


def test_eval_parallel_and_limited_runs_compare_the_same_report(shielded_bundle, capsys):
    from graith.bundle import open_bundle
    from graith.evaluate import run_evaluation_with_report

    b = open_bundle(shielded_bundle)
    ev = b.evaluation("line")
    rows1, rep1 = run_evaluation_with_report(b, ev, jobs=1)
    rows3, rep3 = run_evaluation_with_report(b, ev, jobs=3)
    assert rows1 == rows3 and rep1["episodes"] == rep3["episodes"] and rep1["totals"] == rep3["totals"]
    assert rep1["per_rule"] == rep3["per_rule"]
    capsys.readouterr()
    assert main(["eval", str(shielded_bundle), "--limit", "3", "--json"]) == 0
    (res,) = json.loads(capsys.readouterr().out)
    assert res["shield_report"]["totals"]["episodes"] == {"committed": 3, "rerun": 3, "checked": True}
