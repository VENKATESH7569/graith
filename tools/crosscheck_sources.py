"""Compare the catalogue's graith receipts with the source repositories' own
committed per-seed results, episode by episode.

    git clone https://github.com/darg-labs/popgen   ../popgen
    git clone https://github.com/darg-labs/waremax  ../waremax
    git clone https://github.com/darg-labs/rus      ../rus
    python tools/crosscheck_sources.py --sources ..

Each check names a receipt, the source CSV and the rows in it (policy, env
ID), and maps receipt metrics to CSV columns. It prints one line per check
and exits non-zero if any value differs (to the CSV's 6 decimals).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POPGEN_RESULTS = "popgen/crates/popgen-gym/results"
WAREMAX_RESULTS = "waremax/crates/waremax-gym/python/results"
RUS_RESULTS = "rus/crates/rus-gym/python/results"

CHECKS = [
    # receipt, source CSV, row filter, {receipt metric: CSV column}
    ("popgen-commute-ppo/receipts/commute-sealed.json", f"{POPGEN_RESULTS}/baselines_spatial_v0.csv",
     {"env_id": "Popgen/Commute-v0", "policy": "learned"},
     {"return": "return", "arrived": "arrived", "final_tick": "ticks", "crowding": "crowding"}),
    ("popgen-commute-ppo/receipts/commute-heldout.json", f"{POPGEN_RESULTS}/baselines_heldout_v0.csv",
     {"env_id": "Popgen/CommuteHeldout-v0", "policy": "learned"},
     {"return": "return", "arrived": "arrived", "final_tick": "ticks", "crowding": "crowding"}),
    ("waremax-auction-dispatch/receipts/mixedfleet-tight.json", f"{WAREMAX_RESULTS}/baselines_v1.csv",
     {"env_id": "Waremax/MixedFleetTight-v1", "policy": "auction"},
     {"service_level_pct": "service_level_pct", "on_time_pct": "on_time_pct", "return": "return_routed",
      "decisions": "decisions", "throughput_per_hour": "throughput_per_hour", "p95_lateness_s": "p95_lateness_s"}),
    ("waremax-auction-dispatch/receipts/mixedfleet-urgent.json", f"{WAREMAX_RESULTS}/baselines_v1.csv",
     {"env_id": "Waremax/MixedFleetUrgent-v1", "policy": "auction"},
     {"service_level_pct": "service_level_pct", "on_time_pct": "on_time_pct", "return": "return_routed",
      "decisions": "decisions", "throughput_per_hour": "throughput_per_hour", "p95_lateness_s": "p95_lateness_s"}),
    ("waremax-auction-dispatch/receipts/mixedfleet-tightpeak.json", f"{WAREMAX_RESULTS}/baselines_v1.csv",
     {"env_id": "Waremax/MixedFleetTightPeak-v1", "policy": "auction"},
     {"service_level_pct": "service_level_pct", "on_time_pct": "on_time_pct", "return": "return_routed",
      "decisions": "decisions", "throughput_per_hour": "throughput_per_hour", "p95_lateness_s": "p95_lateness_s"}),
    ("waremax-auction-dispatch/receipts/mixedfleet-tight30s.json", f"{WAREMAX_RESULTS}/baselines_v1_hard.csv",
     {"env_id": "Waremax/MixedFleetTight30s-v1", "policy": "auction"},
     {"service_level_pct": "service_level_pct", "on_time_pct": "on_time_pct", "return": "return_routed",
      "decisions": "decisions", "throughput_per_hour": "throughput_per_hour", "p95_lateness_s": "p95_lateness_s"}),
    ("rus-warehouse-scripted/receipts/warehousesafe-shielded.json", f"{RUS_RESULTS}/baselines_v0.csv",
     {"env_id": "Rus/WarehouseSafe-v0", "policy": "scripted"},
     {"success_pct": ("success", 100.0), "violation_pct": ("violation", 100.0), "return": "return",
      "steps": "steps"}),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default="..", help="folder holding the popgen, waremax and rus clones")
    args = ap.parse_args()
    src = Path(args.sources)
    bad = 0
    for receipt, csv_path, where, cols in CHECKS:
        rp = ROOT / "skills" / receipt
        cp = src / csv_path
        if not rp.is_file() or not cp.is_file():
            print(f"skip  {receipt}: {'receipt' if not rp.is_file() else csv_path} not found")
            continue
        rec = {e["seed"]: e for e in json.loads(rp.read_text())["episodes"]}
        rows = [r for r in csv.DictReader(cp.open()) if all(r[k] == v for k, v in where.items())]
        rows = {int(r["seed"]): r for r in rows}
        diffs = []
        for seed, ep in rec.items():
            row = rows.get(seed)
            if row is None:
                diffs.append(f"seed {seed} not in source")
                continue
            for metric, col in cols.items():
                col, scale = (col, 1.0) if isinstance(col, str) else col
                want = float(row[col]) * scale
                if abs(want - float(ep[metric])) > 1e-6:
                    diffs.append(f"seed {seed} {metric}: receipt {ep[metric]} vs source {want}")
        same = set(rows) == set(rec)
        status = "same" if not diffs and same else "DIFF"
        bad += status != "same"
        print(f"{status:5} {receipt}: {len(rec)} episodes x {len(cols)} metrics vs {csv_path} "
              f"({', '.join(f'{k}={v}' for k, v in where.items())})")
        for d in diffs[:5]:
            print(f"      {d}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
