"""Export every catalogue bundle's receipts to MLflow and to offline W&B runs.

    pip install -e ".[mlflow,wandb]"
    python examples/export_receipts.py --out /tmp/graith-tracking

Writes an MLflow sqlite store (``mlflow.db`` plus ``mlruns/``) and W&B offline
run folders (``wandb/``) under ``--out``. No account, key or network is used.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from graith import open_bundle
from graith.bundle import find_bundles
from graith.tracking import records, to_mlflow, to_wandb

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="graith-tracking", help="folder for the MLflow store and W&B runs")
    ap.add_argument("--skills", default=str(SKILLS))
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    os.chdir(out)  # MLflow's sqlite store keeps artifacts under ./mlruns
    os.environ.setdefault("WANDB_SILENT", "true")
    uri = f"sqlite:///{out / 'mlflow.db'}"
    for path in find_bundles(a.skills):
        recs = records(open_bundle(path))
        ml = to_mlflow(recs, tracking_uri=uri, experiment="graith-catalogue")
        wb = to_wandb(recs, project="graith-catalogue", mode="offline", directory=str(out))
        for r, m, w in zip(recs, ml, wb):
            head = r["params"]["headline"]
            print(f"{r['name']}: {head} = {r['summary'][head]:.3f} ± {r['summary'][head + '.ci95']:.3f} "
                  f"(n={int(r['summary'][head + '.n'])}); mlflow run {m}, wandb offline run {w}")
    print(f"\nMLflow store: {uri}\nW&B offline runs: {out / 'wandb'} (upload later with `wandb sync`)")


if __name__ == "__main__":
    main()
