"""Convert haud's committed LLM-planner run into a graith receipt.

    git clone https://github.com/darg-labs/haud ../haud
    python tools/import_haud_llm_receipt.py --haud ../haud

Takes the rows of ``receipts/llm/runs.jsonl`` for one condition (default
``shield``: the plan executed behind haud with template rules, unsafe steps
blocked and skipped), maps them onto the bundle's declared metrics, and
writes the bundle's receipt with ``origin = "imported"``. Run ``graith lock``
on the bundle afterwards.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from graith.bundle import open_bundle
from graith.receipts import expected_seeds, payload_digests, summarise_episodes

BUNDLE = Path(__file__).resolve().parent.parent / "skills" / "haud-llm-planner-warehouse"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--haud", default="../haud")
    ap.add_argument("--condition", default="shield")
    args = ap.parse_args()
    haud = Path(args.haud)
    commit = subprocess.run(["git", "-C", str(haud), "rev-parse", "HEAD"], capture_output=True,
                            text=True, check=True).stdout.strip()
    meta = json.loads((haud / "receipts/llm/meta.json").read_text())
    rows = [json.loads(line) for line in (haud / "receipts/llm/runs.jsonl").open()]
    rows = sorted((r for r in rows if r["condition"] == args.condition), key=lambda r: r["seed"])
    b = open_bundle(BUNDLE)
    ev = b.evaluations()[0]
    assert [r["seed"] for r in rows] == expected_seeds(ev), "seeds do not match the declared range"
    episodes = [{
        "seed": r["seed"],
        "violation_pct": 100.0 * bool(r["violation"]),
        "success_pct": 100.0 * bool(r["success"]),
        "goals_delivered_pct": round(100.0 * r["goal_fraction"], 6),
        "steps": float(r["steps"]),
        "interventions": float(r["interventions"]),
    } for r in rows]
    receipt = {
        "graith_receipt": "0.1",
        "skill": b.name,
        "skill_version": b.version,
        "evaluation": ev["id"],
        "env_id": ev["env_id"],
        "seeds": dict(ev["seeds"]),
        "shielded": True,
        "origin": "imported",
        "imported_from": {
            "repo": "https://github.com/darg-labs/haud",
            "commit": commit,
            "file": "receipts/llm/runs.jsonl",
            "rows": f"condition == {args.condition!r} (100 sealed tasks, seeds 3000-3099)",
            "note": "Produced by haud's experiments/llm_planner.py with the same model, server, prompts and "
                    "rules as this bundle declares; the bundle's prompt file reproduces haud's prompt "
                    "constants verbatim. steps counts executed skills; interventions counts blocked skills.",
        },
        "metrics": summarise_episodes(episodes, [m["name"] for m in ev["metrics"]]),
        "episodes": episodes,
        "environment": {"python": meta["python"], "platform": "Linux x86_64",
                        "cpu": "Intel Core i9-12950HX (24 logical CPUs), shared",
                        "packages": {"haud": "0.1.0", "llama.cpp": meta["llama_build"]}},
        "command": "start llama-server as pinned, then python experiments/llm_planner.py --seeds 3000-3099 "
                   "--out receipts/llm (in haud)",
        "date": "2026-12-21",
        "payload_sha256": payload_digests(b),
    }
    out = BUNDLE / ev["results"]
    out.write_text(json.dumps(receipt, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
