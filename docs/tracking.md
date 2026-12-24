# Exporting receipts to MLflow and Weights & Biases

`graith export` logs a bundle's evaluation receipts to an experiment tracker,
so a skill's evidence sits next to your own training runs. It re-runs nothing:
it reads the receipts the bundle already carries, after `graith verify` has
checked them, and logs **one run per `[[evaluation]]`**.

Both trackers are optional extras. Neither needs an account for local use.

```bash
pip install "graith[mlflow]"   # mlflow-skinny, plus sqlalchemy and alembic for a local sqlite store
pip install "graith[wandb]"    # wandb
```

## MLflow

```bash
graith export skills/rus-warehouse-scripted --to mlflow \
    --tracking-uri sqlite:///mlflow.db --experiment graith-skills
mlflow ui --backend-store-uri sqlite:///mlflow.db   # needs the full `mlflow` package
```

Without `--tracking-uri`, MLflow's own resolution applies (`MLFLOW_TRACKING_URI`,
then its default), so `MLFLOW_TRACKING_URI=http://your-server:5000 graith export ...`
logs to a tracking server. With a `sqlite:///` store, MLflow writes the run files
under `./mlruns` in the current folder. MLflow 3.x refuses the old plain-folder
(`file:`) store unless `MLFLOW_ALLOW_FILE_STORE=true` is set.

## Weights & Biases

```bash
graith export skills/rus-warehouse-scripted --to wandb --project graith-skills
wandb sync wandb/offline-run-*     # later, to upload (needs a W&B account)
```

Runs are **offline by default**: graith passes `mode="offline"` unless you give
`--mode online` or set `WANDB_MODE`. An offline run is a folder under
`./wandb` (or `--dir`), which `wandb sync` can upload later. Nothing is sent
anywhere by `graith export` itself in offline mode.

## What each run carries

| tracker field | content |
|---|---|
| run name | `<skill>-<version>/<evaluation>` (or `--run-name`) |
| params (MLflow) / config (W&B) | `skill`, `skill_version`, `evaluation`, `env_id`, `seeds.first`, `seeds.last`, `seeds.split`, `seeds.owner`, `episodes`, `shielded`, `deterministic`, `headline`, `policy.kind`, `policy.entry`, `source.repo`, `source.commit`, `safety.fallback`, `packages.*` (the evaluation's pins), `receipt.origin`, `receipt.date`, `receipt.environment.*` and `receipt.packages.*` (what the receipt was made with), `haud.rules` |
| tags (MLflow) / summary `tag/*` and notes (W&B) | `graith.spec`, `graith.version`, `graith.manifest_sha256` (pins every file of the bundle), `graith.receipt_sha256`, `graith.shield_report_sha256`, `graith.archive_sha256` for a `.graith` archive, and `graith.verified` |
| summary metrics | for each receipt metric: the mean as `<metric>`, plus `<metric>.ci95`, `.n`, `.min`, `.max`; with a haud run report, its totals as `haud.episodes`, `haud.interventions`, `haud.blocked`, `haud.traps`, `haud.violations`, `haud.env_violations`, `haud.unknown_states`, `haud.steps` and per rule `haud.rule.<id>.blocked` / `.violated` |
| per-episode metrics | `episode/<metric>` for every episode, with the **seed as the step** (MLflow) or as the x axis (`seed`, W&B) |
| files (MLflow artifacts / one W&B artifact of type `graith-receipt`) | `receipts/<receipt>.json`, `receipts/<shield report>.json`, `bundle/graith.toml`, `bundle/<card>` |

A bundle that does not verify is refused; `--force` exports it anyway and tags
the run `graith.verified=false`. `--id` exports one evaluation. `--json` prints
the run IDs as JSON.

From Python:

```python
from graith import open_bundle
from graith.tracking import export, records

ids = export(open_bundle("skills/rus-warehouse-scripted"), "mlflow",
             tracking_uri="sqlite:///mlflow.db", experiment="graith-skills")
recs = records(open_bundle("skills/rus-warehouse-scripted"))  # the same content, no tracker needed
```

Example: [`examples/export_receipts.py`](../examples/export_receipts.py) exports
every catalogue bundle to a local MLflow store and to offline W&B runs and
prints what it wrote.

## Tests

`tests/test_tracking.py` exports a test bundle to a local sqlite MLflow store
and reads params, tags, metrics, the per-seed history and the artifacts back
with `MlflowClient`; and exports it to W&B in offline mode with no API key and
decodes the offline run file to check config, per-seed history, summary and
the artifact manifest. CI runs these in the `trackers` job.
