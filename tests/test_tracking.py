"""graith export: receipts to MLflow (local sqlite store) and W&B (offline mode).

No account, key or network: MLflow writes to a sqlite file in tmp_path and W&B
runs offline; the W&B test reads the offline run file back.
"""

from __future__ import annotations

import glob
import json
import struct
from pathlib import Path

import pytest

from graith.bundle import open_bundle
from graith.cli import main
from graith.hashing import sha256_bytes, sha256_file
from graith.tracking import ExportError, records, run_record

CATALOGUE = Path(__file__).resolve().parents[1] / "skills"


def _receipt(root: Path) -> dict:
    return json.loads((root / "receipts" / "line.json").read_text())


def test_record_carries_the_receipt(bundle_dir):
    b = open_bundle(bundle_dir)
    (rec,) = records(b)
    receipt = _receipt(bundle_dir)
    assert rec["name"] == "line-walker-0.1.0/line"
    p = rec["params"]
    assert p["skill"] == "line-walker" and p["evaluation"] == "line" and p["env_id"] == "GraithTest/Line-v0"
    assert (p["seeds.first"], p["seeds.last"], p["seeds.split"], p["episodes"]) == (100, 109, "sealed", 10)
    assert p["shielded"] is False and p["policy.kind"] == "callable" and p["packages.gymnasium"] == "1"
    assert rec["tags"]["graith.verified"] == "true"
    assert rec["tags"]["graith.manifest_sha256"] == sha256_bytes((bundle_dir / "graith.toml").read_bytes())
    assert rec["tags"]["graith.receipt_sha256"] == sha256_file(bundle_dir / "receipts" / "line.json")
    for name, s in receipt["metrics"].items():
        assert rec["summary"][name] == pytest.approx(s["mean"])
        assert rec["summary"][f"{name}.ci95"] == pytest.approx(s["ci95"])
        assert rec["summary"][f"{name}.n"] == s["n"]
    assert [seed for seed, _ in rec["episodes"]] == list(range(100, 110))
    by_seed = {e["seed"]: e for e in receipt["episodes"]}
    for seed, vals in rec["episodes"]:
        assert vals["return"] == pytest.approx(by_seed[seed]["return"])
    assert set(rec["files"]) == {"receipts/line.json", "bundle/graith.toml", "bundle/CARD.md"}
    assert not any(k.startswith("haud.") for k in rec["summary"])


def test_export_refuses_a_bundle_that_does_not_verify(bundle_dir, capsys):
    path = bundle_dir / "receipts" / "line.json"
    data = _receipt(bundle_dir)
    data["metrics"]["return"]["mean"] += 1.0
    path.write_text(json.dumps(data))
    with pytest.raises(ExportError, match="does not verify"):
        records(open_bundle(bundle_dir))
    assert main(["export", str(bundle_dir), "--to", "mlflow"]) == 1
    assert "does not verify" in capsys.readouterr().err
    (rec,) = records(open_bundle(bundle_dir), force=True)
    assert rec["tags"]["graith.verified"] == "false"


def test_missing_receipt_is_named(bundle_dir):
    (bundle_dir / "receipts" / "line.json").unlink()
    b = open_bundle(bundle_dir)
    with pytest.raises(ExportError, match="no receipt at receipts/line.json"):
        run_record(b, b.evaluation("line"))


def test_haud_report_totals_become_metrics(bundle_dir):
    b = open_bundle(bundle_dir)
    ev = dict(b.evaluation("line"), shield_report="receipts/line.haud.json")
    report = {"haud_report": "0.1", "rules": [{"id": "R1", "asp": ":- at(3).", "source": ":- at(3)."}],
              "totals": {"episodes": 10, "steps": 60, "interventions": 10, "blocked": 0, "traps": 0,
                         "violations": 0, "env_violations": 0, "unknown_states": 0},
              "per_rule": {"R1": {"blocked": 0, "violated": 0}}}
    (bundle_dir / "receipts" / "line.haud.json").write_text(json.dumps(report))
    rec = run_record(b, ev)
    assert rec["summary"]["haud.interventions"] == 10 and rec["summary"]["haud.violations"] == 0
    assert rec["summary"]["haud.rule.R1.violated"] == 0 and rec["params"]["haud.rules"] == 1
    assert "receipts/line.haud.json" in rec["files"]
    assert rec["tags"]["graith.shield_report_sha256"] == sha256_file(bundle_dir / "receipts" / "line.haud.json")


@pytest.mark.parametrize("name", ["rus-warehouse-scripted", "popgen-commute-ppo"])
def test_catalogue_bundles_export_without_their_providers(name):
    (rec, *_) = records(open_bundle(CATALOGUE / name))
    assert rec["tags"]["graith.verified"] == "true"
    assert rec["params"]["source.commit"] and rec["episodes"]


def test_mlflow_sqlite_store(bundle_dir, tmp_path, monkeypatch, capsys):
    pytest.importorskip("mlflow")
    pytest.importorskip("sqlalchemy")
    from mlflow.tracking import MlflowClient

    monkeypatch.chdir(tmp_path)  # MLflow puts artifacts under ./mlruns for a sqlite store
    monkeypatch.setenv("MLFLOW_DISABLE_AGENT_HINT", "1")
    uri = f"sqlite:///{tmp_path / 'mlflow.db'}"
    assert main(["export", str(bundle_dir), "--to", "mlflow", "--tracking-uri", uri, "--experiment", "robots",
                 "--json"]) == 0
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    (run_id,) = out["runs"]
    client = MlflowClient(uri)
    run = client.get_run(run_id)
    assert client.get_experiment(run.info.experiment_id).name == "robots"
    assert run.info.run_name == "line-walker-0.1.0/line" and run.info.status == "FINISHED"
    assert run.data.params["evaluation"] == "line" and run.data.params["seeds.first"] == "100"
    assert run.data.tags["graith.verified"] == "true"
    receipt = _receipt(bundle_dir)
    assert run.data.metrics["return"] == pytest.approx(receipt["metrics"]["return"]["mean"])
    hist = sorted(client.get_metric_history(run_id, "episode/return"), key=lambda m: m.step)
    assert [m.step for m in hist] == list(range(100, 110))
    by_seed = {e["seed"]: e["return"] for e in receipt["episodes"]}
    assert all(m.value == pytest.approx(by_seed[m.step]) for m in hist)
    arts = {a.path for d in ("receipts", "bundle") for a in client.list_artifacts(run_id, d)}
    assert arts == {"receipts/line.json", "bundle/graith.toml", "bundle/CARD.md"}
    local = client.download_artifacts(run_id, "receipts/line.json", str(tmp_path / "dl"))
    assert sha256_file(local) == run.data.tags["graith.receipt_sha256"]


def _wandb_records(run_file: str) -> list:
    """Decode an offline W&B run file (LevelDB-log framing of wandb Record protos)."""
    from wandb.proto import wandb_internal_pb2 as pb

    data = Path(run_file).read_bytes()
    assert data[:4] == b":W&B"
    block, pos, buf, out = 32768, 7, b"", []
    while pos + 7 <= len(data):
        if block - pos % block < 7:
            pos += block - pos % block
            continue
        _crc, length, kind = struct.unpack("<IHB", data[pos:pos + 7])
        pos += 7
        chunk, pos = data[pos:pos + length], pos + length
        if kind == 0:
            continue
        if kind == 1:
            out.append(chunk)
        elif kind == 2:
            buf = chunk
        elif kind == 3:
            buf += chunk
        elif kind == 4:
            out.append(buf + chunk)
            buf = b""
    recs = []
    for d in out:
        r = pb.Record()
        r.ParseFromString(d)
        recs.append(r)
    return recs


def test_wandb_offline_run(bundle_dir, tmp_path, monkeypatch, capsys):
    pytest.importorskip("wandb")
    for var in ("WANDB_API_KEY", "WANDB_MODE", "WANDB_BASE_URL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("WANDB_SILENT", "true")
    monkeypatch.setenv("WANDB_CONFIG_DIR", str(tmp_path / "cfg"))  # never read ~/.config/wandb
    assert main(["export", str(bundle_dir), "--to", "wandb", "--dir", str(tmp_path), "--project", "robots"]) == 0
    assert "wandb run" in capsys.readouterr().out
    (run_file,) = glob.glob(str(tmp_path / "wandb" / "offline-run-*" / "run-*.wandb"))
    recs = _wandb_records(run_file)
    (run,) = [r.run for r in recs if r.WhichOneof("record_type") == "run"]
    assert run.project == "robots" and run.display_name == "line-walker-0.1.0/line" and run.job_type == "graith-receipt"
    config = {u.key: json.loads(u.value_json) for u in run.config.update}
    assert config["evaluation"] == "line" and config["seeds.first"] == 100 and config["skill"] == "line-walker"
    rows = []
    for r in recs:
        if r.WhichOneof("record_type") == "history":
            row = {"/".join(i.nested_key) or i.key: json.loads(i.value_json) for i in r.history.item}
            if "seed" in row:
                rows.append(row)
    receipt = _receipt(bundle_dir)
    by_seed = {e["seed"]: e["return"] for e in receipt["episodes"]}
    assert [row["seed"] for row in rows] == list(range(100, 110))
    assert all(row["episode/return"] == pytest.approx(by_seed[row["seed"]]) for row in rows)
    summary = {}
    for r in recs:
        if r.WhichOneof("record_type") == "summary":
            for u in r.summary.update:
                summary["/".join(u.nested_key) or u.key] = json.loads(u.value_json)
    assert summary["return"] == pytest.approx(receipt["metrics"]["return"]["mean"])
    assert summary["tag/graith.verified"] == "true"
    (art,) = [r.artifact for r in recs if r.WhichOneof("record_type") == "artifact"]
    assert art.type == "graith-receipt" and art.name == "line-walker-line"
    assert {e.path for e in art.manifest.contents} == {"receipts/line.json", "bundle/graith.toml", "bundle/CARD.md"}
