"""Export evaluation receipts to experiment trackers: MLflow and Weights & Biases.

``graith export BUNDLE --to mlflow|wandb`` logs one tracker run per
``[[evaluation]]`` from the receipts the bundle already carries; it re-runs
nothing. Each run gets:

* **params / config**: skill name and version, evaluation id, env ID, seed
  range and split, shielded or not, policy kind and entry, source repo and
  commit, the packages the receipt was made with;
* **tags**: the graith format, the SHA-256 of ``graith.toml`` (which pins every
  file in the bundle), of the receipt and of the haud run report, and whether
  ``graith verify`` passed;
* **summary metrics**: per metric the receipt's mean, 95% CI half-width, n,
  min and max (``return``, ``return.ci95``, ...), plus the haud run report's
  totals (``haud.interventions``, ``haud.violations``, ...) when there is one;
* **per-episode metrics**: ``episode/<metric>`` with the seed as the step;
* **files**: the receipt, the haud run report, ``graith.toml`` and the card.

Both trackers are optional extras (``pip install "graith[mlflow]"`` or
``"graith[wandb]"``); the record itself (:func:`run_record`) needs neither.
Nothing here needs an account: MLflow writes to whatever tracking URI it is
given (a local ``sqlite:///`` file works), and W&B runs in offline mode unless
told otherwise.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

from graith import SPEC, __version__
from graith.bundle import Bundle
from graith.hashing import sha256_bytes, sha256_file
from graith.receipts import load_receipt

TRACKERS = ("mlflow", "wandb")


class ExportError(Exception):
    """The bundle cannot be exported (no receipt, verify failed, tracker missing)."""


def _flat(prefix: str, d: dict[str, Any], out: dict[str, Any]) -> None:
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            _flat(key, v, out)
        elif v is not None:
            out[key] = v if isinstance(v, (str, int, float, bool)) else json.dumps(v, sort_keys=True)


def run_record(bundle: Bundle, ev: dict[str, Any], verified: bool | None = None) -> dict[str, Any]:
    """Everything one tracker run carries for evaluation ``ev``, tracker-neutral.

    Keys: ``name``, ``params``, ``tags``, ``summary`` (metric name -> float),
    ``episodes`` (list of ``(seed, {metric: value})``) and ``files``
    (artifact path inside the run -> absolute file path).
    """
    path = bundle.path(ev["results"])
    if not path.is_file():
        raise ExportError(f"{bundle.label}: evaluation {ev['id']!r} has no receipt at {ev['results']} "
                          f"(run graith eval --write first)")
    rec = load_receipt(bundle, ev)
    m = bundle.manifest
    pol, src = m.get("policy", {}), m.get("source", {})
    seeds = ev["seeds"]
    params: dict[str, Any] = {
        "skill": bundle.name,
        "skill_version": bundle.version,
        "evaluation": ev["id"],
        "env_id": ev["env_id"],
        "seeds.first": int(seeds["first"]),
        "seeds.last": int(seeds["last"]),
        "seeds.split": seeds.get("split", ""),
        "episodes": len(rec["episodes"]),
        "shielded": bool(ev.get("shielded", False)),
        "deterministic": bool(ev.get("deterministic", False)),
        "headline": ev.get("headline", ""),
        "policy.kind": pol.get("kind", ""),
        "policy.entry": pol.get("entry", ""),
        "receipt.origin": rec.get("origin", ""),
        "receipt.date": rec.get("date", ""),
    }
    if seeds.get("owner"):
        params["seeds.owner"] = seeds["owner"]
    if src:
        params["source.repo"] = src.get("repo", "")
        params["source.commit"] = src.get("commit", "")
    if m.get("safety", {}).get("fallback"):
        params["safety.fallback"] = m["safety"]["fallback"]
    _flat("packages", dict(ev.get("packages", {})), params)
    env = rec.get("environment") or {}
    _flat("receipt.environment", {k: v for k, v in env.items() if k != "packages"}, params)
    _flat("receipt.packages", env.get("packages") or {}, params)
    params = {k: v for k, v in params.items() if v != ""}

    tags = {
        "graith.spec": SPEC,
        "graith.version": __version__,
        "graith.manifest_sha256": sha256_bytes(bundle.manifest_bytes),
        "graith.receipt_sha256": sha256_file(path),
        "graith.receipt": ev["results"],
    }
    if bundle.archive:
        tags["graith.archive_sha256"] = sha256_file(bundle.archive)
    if verified is not None:
        tags["graith.verified"] = "true" if verified else "false"

    summary: dict[str, float] = {}
    for name, s in rec.get("metrics", {}).items():
        summary[name] = float(s["mean"])
        for k in ("ci95", "n", "min", "max"):
            if s.get(k) is not None:
                summary[f"{name}.{k}"] = float(s[k])

    files = {f"receipts/{os.path.basename(ev['results'])}": str(path),
             "bundle/graith.toml": str(bundle.root / "graith.toml")}
    if m.get("card") and bundle.path(m["card"]).is_file():
        files[f"bundle/{m['card']}"] = str(bundle.path(m["card"]))

    if ev.get("shield_report") and bundle.path(ev["shield_report"]).is_file():
        sr_path = bundle.path(ev["shield_report"])
        sr = json.loads(sr_path.read_text(encoding="utf-8"))
        tags["graith.shield_report_sha256"] = sha256_file(sr_path)
        tags["graith.shield_report"] = ev["shield_report"]
        for k, v in (sr.get("totals") or {}).items():
            summary[f"haud.{k}"] = float(v)
        for rid, counts in (sr.get("per_rule") or {}).items():
            for k, v in (counts or {}).items():
                summary[f"haud.rule.{rid}.{k}"] = float(v)
        params["haud.rules"] = len(sr.get("rules") or [])
        files[f"receipts/{os.path.basename(ev['shield_report'])}"] = str(sr_path)

    episodes = []
    for ep in sorted(rec["episodes"], key=lambda e: int(e["seed"])):
        vals = {k: float(v) for k, v in ep.items() if k != "seed" and isinstance(v, (int, float))
                and not isinstance(v, bool)}
        episodes.append((int(ep["seed"]), vals))

    return {"name": f"{bundle.name}-{bundle.version}/{ev['id']}", "params": params, "tags": tags,
            "summary": summary, "episodes": episodes, "files": files}


def _verify(bundle: Bundle, force: bool) -> bool:
    from graith.verify import verify

    rep = verify(bundle)
    if not rep.passed and not force:
        raise ExportError(f"{bundle.label} does not verify; refusing to export its receipts "
                          f"(run graith verify to see why, or pass --force)\n{rep.render()}")
    return rep.passed


def records(bundle: Bundle, eval_id: str | None = None, force: bool = False) -> list[dict[str, Any]]:
    """One :func:`run_record` per evaluation (or just ``eval_id``), after ``graith verify``."""
    verified = _verify(bundle, force)
    evs = [bundle.evaluation(eval_id)] if eval_id else bundle.evaluations()
    if not evs:
        raise ExportError(f"{bundle.label} declares no evaluation")
    return [run_record(bundle, ev, verified=verified) for ev in evs]


def to_mlflow(recs: list[dict[str, Any]], tracking_uri: str | None = None, experiment: str = "graith",
              run_name: str | None = None) -> list[str]:
    """Log each record as one MLflow run; returns the run IDs."""
    try:
        import mlflow
        from mlflow.tracking import MlflowClient
    except ImportError as e:
        raise ExportError('MLflow export needs mlflow: pip install "graith[mlflow]"') from e
    if tracking_uri:
        mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient()
    exp = client.get_experiment_by_name(experiment)
    exp_id = exp.experiment_id if exp else client.create_experiment(experiment)
    ids = []
    for r in recs:
        run = client.create_run(exp_id, run_name=run_name or r["name"], tags=r["tags"])
        rid = run.info.run_id
        from mlflow.entities import Metric, Param

        params = [Param(k, str(v)) for k, v in r["params"].items()]
        now = int(time.time() * 1000)
        metrics = [Metric(k, v, now, 0) for k, v in r["summary"].items()]
        metrics += [Metric(f"episode/{k}", v, now, seed) for seed, vals in r["episodes"] for k, v in vals.items()]
        for i in range(0, len(params), 100):
            client.log_batch(rid, params=params[i:i + 100])
        for i in range(0, len(metrics), 1000):
            client.log_batch(rid, metrics=metrics[i:i + 1000])
        for dest, src in r["files"].items():
            client.log_artifact(rid, src, artifact_path=os.path.dirname(dest) or None)
        client.set_terminated(rid)
        ids.append(rid)
    return ids


def to_wandb(recs: list[dict[str, Any]], project: str = "graith", entity: str | None = None,
             mode: str | None = None, directory: str | None = None, run_name: str | None = None) -> list[str]:
    """Log each record as one W&B run (offline unless ``mode``/``WANDB_MODE`` says
    otherwise); returns the run IDs. Offline runs can be uploaded later with ``wandb sync``."""
    try:
        import wandb
    except ImportError as e:
        raise ExportError('W&B export needs wandb: pip install "graith[wandb]"') from e
    mode = mode or os.environ.get("WANDB_MODE") or "offline"
    ids = []
    for r in recs:
        run = wandb.init(project=project, entity=entity, mode=mode, dir=directory, name=run_name or r["name"],
                         job_type="graith-receipt", config=r["params"],
                         tags=[f"{k}={v}"[:64] for k, v in r["tags"].items()
                               if k in ("graith.spec", "graith.verified")],
                         notes=json.dumps(r["tags"], sort_keys=True), reinit="create_new")
        try:
            run.define_metric("seed")
            run.define_metric("episode/*", step_metric="seed")
            for seed, vals in r["episodes"]:
                run.log({"seed": seed, **{f"episode/{k}": v for k, v in vals.items()}})
            for k, v in {**r["summary"], **{f"tag/{k}": v for k, v in r["tags"].items()}}.items():
                run.summary[k] = v
            art = wandb.Artifact(name=f"{r['params']['skill']}-{r['params']['evaluation']}".replace("/", "-"),
                                 type="graith-receipt", metadata=r["tags"])
            for dest, src in r["files"].items():
                art.add_file(src, name=dest)
            run.log_artifact(art)
            ids.append(run.id)
        finally:
            run.finish()
    return ids


def export(bundle: Bundle, to: str, eval_id: str | None = None, force: bool = False, **kw) -> list[str]:
    """Verify ``bundle`` and log its receipts to ``to`` (``mlflow`` or ``wandb``)."""
    if to not in TRACKERS:
        raise ExportError(f"unknown tracker {to!r}; choose one of {TRACKERS}")
    recs = records(bundle, eval_id, force=force)
    return to_mlflow(recs, **kw) if to == "mlflow" else to_wandb(recs, **kw)
