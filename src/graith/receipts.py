"""Evaluation receipts: read, check against the manifest, summarise."""

from __future__ import annotations

import json
from typing import Any

from graith.bundle import Bundle
from graith.manifest import schema_errors
from graith.stats import summarize


def load_receipt(bundle: Bundle, ev: dict[str, Any]) -> dict[str, Any]:
    path = bundle.path(ev["results"])
    return json.loads(path.read_text(encoding="utf-8"))


def expected_seeds(ev: dict[str, Any]) -> list[int]:
    s = ev["seeds"]
    return list(range(int(s["first"]), int(s["last"]) + 1))


def summarise_episodes(episodes: list[dict[str, Any]], metric_names: list[str]) -> dict[str, Any]:
    out = {}
    for name in metric_names:
        vals = [ep[name] for ep in episodes if ep.get(name) is not None]
        if vals:
            out[name] = summarize(vals)
    return out


def receipt_problems(bundle: Bundle, ev: dict[str, Any], rec: dict[str, Any]) -> list[str]:
    """Why ``rec`` is not a valid receipt for evaluation ``ev`` (empty if it is)."""
    probs = [f"schema: {e}" for e in schema_errors(rec, "receipt-0.1.schema.json")]
    if probs:
        return probs
    if rec["skill"] != bundle.name:
        probs.append(f"receipt is for skill {rec['skill']!r}, not {bundle.name!r}")
    if rec["evaluation"] != ev["id"]:
        probs.append(f"receipt is for evaluation {rec['evaluation']!r}, not {ev['id']!r}")
    if rec["env_id"] != ev["env_id"]:
        probs.append(f"receipt env_id {rec['env_id']!r} != manifest {ev['env_id']!r}")
    if bool(rec["shielded"]) != bool(ev.get("shielded", False)):
        probs.append("receipt and manifest disagree on whether the run was shielded")
    seeds = [int(ep["seed"]) for ep in rec["episodes"]]
    want = expected_seeds(ev)
    if sorted(seeds) != want:
        missing = sorted(set(want) - set(seeds))[:5]
        extra = sorted(set(seeds) - set(want))[:5]
        probs.append(f"episodes do not cover seeds {want[0]}-{want[-1]} exactly once "
                     f"(missing {missing}, extra {extra})")
    names = [m["name"] for m in ev["metrics"]]
    for n in names:
        if n not in rec["metrics"]:
            probs.append(f"metric {n!r} missing from the receipt summary")
    recomputed = summarise_episodes(rec["episodes"], names)
    for n, s in recomputed.items():
        got = rec["metrics"].get(n)
        if got and (abs(got["mean"] - s["mean"]) > 1e-6 or abs(got["ci95"] - s["ci95"]) > 1e-6
                    or got["n"] != s["n"]):
            probs.append(f"metric {n!r}: summary {got['mean']} ± {got['ci95']} (n={got['n']}) does not "
                         f"match its episodes ({s['mean']} ± {s['ci95']}, n={s['n']})")
    for rel, digest in rec.get("payload_sha256", {}).items():
        want_digest = bundle.manifest.get("files", {}).get(rel)
        if want_digest is None:
            probs.append(f"receipt binds payload {rel!r}, which is not in [files]")
        elif want_digest != digest:
            probs.append(f"receipt was produced with a different {rel} (sha256 {digest[:12]}…, "
                         f"bundle has {want_digest[:12]}…)")
    return probs


def payload_digests(bundle: Bundle) -> dict[str, str]:
    """The [files] hashes of the policy payload and safety rules a receipt binds."""
    m = bundle.manifest
    files = m.get("files", {})
    rels = list(m.get("policy", {}).get("files", [])) + list(m.get("safety", {}).get("rules", []) or [])
    if isinstance(m.get("policy", {}).get("prompt"), str):
        rels.append(m["policy"]["prompt"])
    return {r: files[r] for r in sorted(set(rels)) if r in files}
