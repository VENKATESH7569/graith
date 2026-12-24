from __future__ import annotations

import json

import pytest

from graith.bundle import open_bundle
from graith.cli import main
from graith.evaluate import EvalError, compare, episode_row, metric_value, run_evaluation
from graith.lock import lock
from graith.receipts import load_receipt
from graith.stats import summarize, t_crit95


def test_t_critical_values():
    assert abs(t_crit95(29) - 2.045) < 1e-3
    assert abs(t_crit95(9) - 2.262) < 1e-3
    s = summarize([1.0, 2.0, 3.0])
    assert s["mean"] == 2.0 and abs(s["ci95"] - 2.484) < 1e-3


def test_receipt_written_by_eval(bundle_dir):
    b = open_bundle(bundle_dir)
    rec = load_receipt(b, b.evaluation("line"))
    assert rec["origin"] == "graith-eval"
    assert [e["seed"] for e in rec["episodes"]] == list(range(100, 110))
    # seed 100 starts at 100 % 3 = 1: five steps right, through the hazard at 3
    ep = rec["episodes"][0]
    assert ep["steps"] == 5 and ep["violation"] == 1.0 and ep["final_pos"] == 6
    assert ep["return"] == pytest.approx(0.5)


def test_eval_reproduces(bundle_dir, capsys):
    assert main(["eval", str(bundle_dir)]) == 0
    assert "REPRODUCED" in capsys.readouterr().out


def test_eval_parallel_matches_serial(bundle_dir):
    b = open_bundle(bundle_dir)
    ev = b.evaluation("line")
    assert run_evaluation(b, ev, jobs=3) == run_evaluation(b, ev, jobs=1)


def test_eval_reports_a_diff(bundle_dir, capsys):
    p = bundle_dir / "receipts" / "line.json"
    rec = json.loads(p.read_text())
    rec["episodes"][2]["return"] += 0.25
    from graith.receipts import summarise_episodes

    rec["metrics"] = summarise_episodes(rec["episodes"], list(rec["metrics"]))
    p.write_text(json.dumps(rec))
    lock(bundle_dir)
    assert main(["eval", str(bundle_dir)]) == 1
    out = capsys.readouterr().out
    assert "DOES NOT MATCH" in out and "seeds [102]" in out


def test_eval_limit_and_unknown_id(bundle_dir, capsys):
    assert main(["eval", str(bundle_dir), "--limit", "3"]) == 0
    assert "3 episode(s)" in capsys.readouterr().out
    assert main(["eval", str(bundle_dir), "--id", "nope"]) == 2
    assert main(["eval", str(bundle_dir), "--id", "nope", "--json"]) == 2
    assert json.loads(capsys.readouterr().out)[0]["status"] == "error"


@pytest.mark.parametrize("limit", ["3", "0"])
def test_eval_write_limit_refused_before_execution(tmp_path, monkeypatch, capsys, limit):
    from bundle_factory import make_bundle

    root = make_bundle(tmp_path / "partial", write_receipt=False)

    def unexpected_evaluation(*args, **kwargs):
        pytest.fail("run_evaluation must not be called for --write with --limit")

    monkeypatch.setattr("graith.evaluate.run_evaluation", unexpected_evaluation)
    assert main(["eval", str(root), "--write", "--limit", limit]) == 2
    assert "--write needs the full seed range; drop --limit" in capsys.readouterr().out
    assert not (root / "receipts" / "line.json").exists()


def test_tolerance_on_noisy_env(tmp_path):
    from bundle_factory import make_bundle

    root = make_bundle(tmp_path / "noisy", env_id="GraithTest/NoisyLine-v0", deterministic=False,
                       tolerance=0.05)
    b = open_bundle(root)
    ev = b.evaluation("line")
    rec = load_receipt(b, ev)
    rows = run_evaluation(b, ev)
    ok, text = compare(ev, rec, rows)
    assert ok, text  # same seeds, same noise
    rows[0]["return"] += 1.0  # shift the mean by 0.1 > 0.05
    ok, text = compare(ev, rec, rows)
    assert not ok


def test_space_fingerprint_mismatch(bundle_dir, capsys):
    text = (bundle_dir / "graith.toml").read_text()
    import re

    text = re.sub(r'sha256 = "[0-9a-f]{64}"', 'sha256 = "' + "1" * 64 + '"', text, count=1)
    (bundle_dir / "graith.toml").write_text(text)
    assert main(["eval", str(bundle_dir)]) == 1
    assert "space fingerprint mismatch" in capsys.readouterr().out


def test_eval_json_comparison(bundle_dir, capsys):
    args = ["eval", str(bundle_dir), "--json"]
    assert main(args) == 0
    result, = json.loads(capsys.readouterr().out)
    assert result["id"] == "line" and result["mode"] == "episode"
    assert result["reproduced"] and result["episodes"] == 10
    metric = result["metrics"]["return"]
    assert metric["receipt"] == metric["rerun"]
    assert "ci95" in metric["receipt"] and metric["ok"]
    assert metric["delta_mean"] == metric["max_abs_delta_episode"] == 0
    assert result["differing_seeds"] == []

    p = bundle_dir / "receipts" / "line.json"
    rec = json.loads(p.read_text())
    rec["episodes"][2]["return"] += 0.25
    from graith.receipts import summarise_episodes

    rec["metrics"] = summarise_episodes(rec["episodes"], list(rec["metrics"]))
    p.write_text(json.dumps(rec))
    lock(bundle_dir)
    assert main(args) == 1
    result, = json.loads(capsys.readouterr().out)
    assert not result["reproduced"] and result["differing_seeds"] == [102]
    metric = result["metrics"]["return"]
    assert not metric["ok"] and metric["max_abs_delta_episode"] == 0.25
    assert metric["delta_mean"] == pytest.approx(-0.025)


def test_eval_json_skip_and_error(bundle_dir, capsys, monkeypatch):
    from graith import evaluate

    p = bundle_dir / "graith.toml"
    p.write_text(p.read_text().replace("deterministic = true", 'needs = "simulator"\ndeterministic = true'))
    lock(bundle_dir)
    args = ["eval", str(bundle_dir), "--json"]
    assert main(args) == 0
    result, = json.loads(capsys.readouterr().out)
    assert result["status"] == "skipped" and result["needs"] == "simulator"

    def fail(*args, **kwargs):
        raise RuntimeError("no simulator")

    monkeypatch.setattr(evaluate, "run_evaluation", fail)
    assert main([*args, "--with-external"]) == 1
    result, = json.loads(capsys.readouterr().out)
    assert result["status"] == "error" and result["error"] == "no simulator"


@pytest.mark.parametrize(("source", "expected"), [
    ("return", 8.5),
    ("steps", 2.0),
    ("info.goals.done", 3.0),
    ("info_any.hit", 1.0),
    ("info_any.reset", 0.0),
    ("info_sum.hit", 1.0),
    ("info_sum.cost", 7.0),
    ("info_max.cost", 5.0),
    ("info.goals.done/info.goals.total", 0.75),
    ("info_sum.cost/steps", 3.5),
    ("info.missing", None),
    ("info_sum.missing", None),
    ("info.missing/steps", None),
    ("return/info.missing", None),
    ("return/info.hit", None),
])
def test_metric_sources(source, expected):
    infos = [
        {"cost": 99, "hit": True, "reset": True},
        {"cost": 5, "hit": True, "reset": False},
        {"cost": 2, "hit": False, "reset": False, "goals": {"done": 3, "total": 4}},
    ]
    assert metric_value(source, 8.5, 2, infos) == expected


def test_metric_without_steps():
    assert metric_value("info_max.cost", 0, 0, []) == 0
    assert metric_value("info_max.cost", 0, 0, [{"cost": 99}]) == 0
    assert metric_value("info.cost", 0, 0, []) is None
    with pytest.raises(EvalError, match="unknown metric source"):
        metric_value("info_min.cost", 0, 1, [{}, {"cost": 2}])


def test_episode_row_scales_only_available_values():
    ev = {"metrics": [
        {"name": "percent", "source": "return/steps", "scale": 100},
        {"name": "absent", "source": "info.missing", "scale": 100},
    ]}
    ep = {"return": 1, "steps": 3, "infos": [{}]}
    assert episode_row(ev, 42, ep) == {"seed": 42, "percent": 33.333333, "absent": None}


@pytest.mark.parametrize("shield", ["guard", "extra"])
def test_deps_lists_providers_then_shield_once(tmp_path, capsys, shield):
    from bundle_factory import make_bundle

    root = make_bundle(tmp_path / "walker", write_receipt=False)
    with (root / "graith.toml").open("a") as manifest:
        manifest.write(f'''
[[target.provider]]
package = "extra"
version = "1.0.0"
import = "extra"
source = "extra==1.0.0"

[safety.shield]
package = "{shield}"
version = "1.0.0"
import = "{shield}"
source = "{shield}==1.0.0"
''')
    assert main(["deps", str(root)]) == 0
    expected = ["graith-testenv==0.0.0", "extra==1.0.0"]
    if shield == "guard":
        expected.append("guard==1.0.0")
    assert capsys.readouterr().out.splitlines() == expected
