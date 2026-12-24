"""haud run reports (``haud/report-0.1``) carried with a shielded evaluation.

An ``[[evaluation]]`` may name ``shield_report``: haud's own record of what the
shield did over the evaluation's episodes (the rules it checked with their
source text, the seeds, and per-episode and total counts of interventions,
blocked actions, traps and violations; format in haud's ``docs/evidence.md``).

* ``graith verify`` checks the file is a valid ``haud/report-0.1`` report (this
  module re-implements haud's structural checks, so verifying needs no haud),
  that its seeds are exactly the evaluation's, that its rules are the bundle's
  static rules (per-task ``instance_rules`` change after every reset and are
  only noted), and that the shield's unsafe-action handling matches
  ``safety.fallback``.
* ``graith eval`` re-records the report with ``haud.RunRecorder`` while it
  re-runs the episodes and diffs the totals against the committed report;
  ``graith eval --write`` writes the fresh report next to the receipt.
"""

from __future__ import annotations

import json
import re
from typing import Any

from graith.bundle import Bundle

FORMAT = "0.1"
EPISODE_COUNTS = ("steps", "interventions", "blocked", "traps", "violations", "env_violations", "unknown_states")
TOTALS = ("episodes",) + EPISODE_COUNTS
# Counts that must match exactly even when the evaluation is not deterministic:
# the safety claim (no violations) and the run's size.
SAFETY_TOTALS = ("episodes", "violations", "env_violations")


def load(bundle: Bundle, ev: dict[str, Any]) -> dict[str, Any]:
    return json.loads(bundle.path(ev["shield_report"]).read_text(encoding="utf-8"))


def format_problems(report: Any) -> list[str]:
    """How ``report`` departs from ``haud/report-0.1`` (the checks of ``haud.report.validate``)."""
    if not isinstance(report, dict):
        return ["a haud report is a JSON object"]
    out: list[str] = []
    if report.get("haud_report") != FORMAT:
        out.append(f'haud_report must be "{FORMAT}"')
    for key in ("run", "rules", "seeds", "totals", "per_rule", "episodes", "shield"):
        if key not in report:
            out.append(f"missing {key}")
    rules = report.get("rules") or []
    ids = [r.get("id") for r in rules if isinstance(r, dict)]
    if len(ids) != len(rules) or len(set(ids)) != len(ids):
        out.append("rules must be objects with unique ids")
    for r in rules:
        if isinstance(r, dict) and not (r.get("asp") and r.get("source")):
            out.append(f"rule {r.get('id')} needs asp and source")
    totals = report.get("totals") or {}
    episodes = report.get("episodes") or []
    for k in TOTALS:
        if not isinstance(totals.get(k), int) or isinstance(totals.get(k), bool) or totals[k] < 0:
            out.append(f"totals.{k} must be a non-negative integer")
    if isinstance(totals.get("episodes"), int) and totals["episodes"] != len(episodes):
        out.append("totals.episodes must equal the number of episodes")
    for k in EPISODE_COUNTS:
        if isinstance(totals.get(k), int) and totals[k] != sum(int(e.get(k, 0)) for e in episodes):
            out.append(f"totals.{k} must equal the sum over episodes")
    if len(report.get("seeds") or []) != len(episodes):
        out.append("seeds must list one seed per episode")
    unknown = set(report.get("per_rule") or {}) - set(ids) - {"table"}
    if unknown:
        out.append(f"per_rule names unknown rules: {sorted(unknown)}")
    return out


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip()


def expected_shield(fallback: str) -> tuple[str, str]:
    """(on_unsafe, fallback) of the ShieldWrapper graith builds for ``safety.fallback``."""
    return ("block", "first_safe") if fallback == "block" else ("replace", fallback)


def envelope_problems(bundle: Bundle, ev: dict[str, Any], report: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(errors, notes): does ``report`` belong to evaluation ``ev`` of this bundle?"""
    from graith.receipts import expected_seeds
    from graith.shield import static_rules

    errors: list[str] = []
    notes: list[str] = []
    if not ev.get("shielded"):
        errors.append("a shield report belongs to a shielded evaluation (shielded = true)")
    if report.get("env_id") not in (None, ev["env_id"]):
        errors.append(f"shield report env_id {report.get('env_id')!r} != evaluation env_id {ev['env_id']!r}")
    want = expected_seeds(ev)
    seeds = report.get("seeds") or []
    if sorted(s for s in seeds if isinstance(s, int)) != want or len(seeds) != len(want):
        missing = sorted(set(want) - set(seeds))[:5]
        extra = sorted(set(seeds) - set(want), key=str)[:5]
        errors.append(f"shield report seeds do not match the evaluation's {want[0]}-{want[-1]} "
                      f"(missing {missing}, extra {extra})")
    saf = bundle.manifest["safety"]
    rules = [r for r in report.get("rules") or [] if isinstance(r, dict)]
    forms = [{_norm(r.get("asp", "")), _norm(r.get("source", ""))} for r in rules]
    static = static_rules(bundle)
    absent = [r for r in static if not any(_norm(r) in f for f in forms)]
    if absent:
        errors.append(f"rules in the safety envelope but not in the shield report: {absent[:5]}")
    stat_norm = {_norm(r) for r in static}
    others = [r.get("id") for r, f in zip(rules, forms) if not (f & stat_norm)]
    if others:
        if saf.get("instance_rules"):
            notes.append(f"{len(others)} rule(s) in the shield report come from the task instance "
                         f"(safety.instance_rules) and are not compared")
        else:
            errors.append(f"rules in the shield report but not in the safety envelope: {others[:5]}")
    shield = report.get("shield") or {}
    on_unsafe, fb = expected_shield(saf.get("fallback", "first_safe"))
    if shield.get("on_unsafe") != on_unsafe or shield.get("fallback") != fb:
        errors.append(f"shield report was made with on_unsafe={shield.get('on_unsafe')!r}, "
                      f"fallback={shield.get('fallback')!r}; safety.fallback = "
                      f"{saf.get('fallback', 'first_safe')!r} gives on_unsafe={on_unsafe!r}, fallback={fb!r}")
    return errors, notes


def merge(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """One report from reports recorded on disjoint seed chunks (``graith eval --jobs``)."""
    if len(parts) == 1:
        return parts[0]
    out = dict(parts[0])
    episodes = sorted((e for p in parts for e in p["episodes"]), key=lambda e: e["seed"])
    out["episodes"] = episodes
    out["seeds"] = [e["seed"] for e in episodes]
    totals = {k: sum(int(e[k]) for e in episodes) for k in EPISODE_COUNTS}
    out["totals"] = {"episodes": len(episodes), **totals}
    per_rule: dict[str, dict[str, int]] = {}
    for p in parts:
        for rid, c in (p.get("per_rule") or {}).items():
            acc = per_rule.setdefault(rid, {"blocked": 0, "violated": 0})
            for k in acc:
                acc[k] += int(c.get(k, 0))
    out["per_rule"] = per_rule
    return out


def restrict(report: dict[str, Any], seeds: list[int]) -> dict[str, Any]:
    """The committed report cut to ``seeds`` (``graith eval --limit``); totals recomputed."""
    keep = set(seeds)
    episodes = [e for e in report.get("episodes") or [] if e.get("seed") in keep]
    out = dict(report, episodes=episodes, seeds=[e["seed"] for e in episodes])
    out["totals"] = {"episodes": len(episodes), **{k: sum(int(e.get(k, 0)) for e in episodes) for k in EPISODE_COUNTS}}
    return out


def compare_totals(ev: dict[str, Any], committed: dict[str, Any], fresh: dict[str, Any]) -> dict[str, Any]:
    """Diff the re-recorded totals against the committed report. A deterministic
    evaluation must match every total; any other must match the episode count and
    both violation counts, and the other totals are shown."""
    keys = TOTALS if ev.get("deterministic") else SAFETY_TOTALS
    old, new = committed.get("totals") or {}, fresh.get("totals") or {}
    rows = {k: {"committed": old.get(k), "rerun": new.get(k), "checked": k in keys} for k in TOTALS}
    bad = [k for k in keys if old.get(k) != new.get(k)]
    return {"path": ev["shield_report"], "totals": rows, "differing": bad, "reproduced": not bad}


def render(result: dict[str, Any]) -> str:
    lines = [f"  shield report {result['path']} (haud/report-0.1):"]
    for k, r in result["totals"].items():
        mark = "" if not r["checked"] else ("ok" if r["committed"] == r["rerun"] else "DIFFERS")
        lines.append(f"    {k:16} {str(r['committed']):>10} {str(r['rerun']):>10}  {mark}")
    lines.append(f"  => shield report {'REPRODUCED' if result['reproduced'] else 'DOES NOT MATCH'}")
    return "\n".join(lines)


def write(bundle: Bundle, ev: dict[str, Any], report: dict[str, Any]) -> None:
    out = bundle.path(ev["shield_report"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
