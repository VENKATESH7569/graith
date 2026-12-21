from __future__ import annotations

import pytest

from graith.rules import RuleSyntaxError, check_denial, read_rule_file, split_program


@pytest.mark.parametrize("rule", [
    ":- at(r2,depot).",
    ":- carrying(r3,_).",
    ":- at(R1,L), at(R2,L), R1 != R2.",
    ":- battery(B), B < 2, not at(depot).",
    ":- holds(at((3,3)), T).",
])
def test_good_denials(rule):
    check_denial(rule)


@pytest.mark.parametrize("rule", [
    ":- at(r2,depot)",          # no final dot
    "at(r2,depot).",            # a fact, not a denial
    ":- at(r2,depot",           # unbalanced
    ":- not at(X).",            # unsafe variable
    ":- B < 2.",                # unsafe variable in a comparison
    ":- at(r2,depot). extra",
])
def test_bad_denials(rule):
    with pytest.raises(RuleSyntaxError):
        check_denial(rule)


def test_split_program_and_comments():
    text = "% header\n:- at(3).  % hazard\n:- at(R,L),\n   barred(R,L).\n"
    assert split_program(text) == [":- at(3).", ":- at(R,L), barred(R,L)."]


def test_english_file(tmp_path):
    p = tmp_path / "r.txt"
    p.write_text("# site rules\nrobot r2 must never enter location depot\n\n")
    rf = read_rule_file(p)
    assert rf.kind == "english" and rf.rules == ["robot r2 must never enter location depot"]


def test_unknown_suffix(tmp_path):
    p = tmp_path / "r.yaml"
    p.write_text("x")
    with pytest.raises(RuleSyntaxError):
        read_rule_file(p)
