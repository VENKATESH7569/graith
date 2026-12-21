"""``graith card``: render the human-readable skill card.

The card is built from three sources, so it cannot drift from the bundle:
the author's prose (``card`` in the manifest, with "What it does" and
"Limits" sections), the manifest itself (target, policy, safety envelope)
and the receipts (every number on the card comes from a receipt).
"""

from __future__ import annotations

import json
import re
from typing import Any

from graith.bundle import Bundle
from graith.hashing import sha256_bytes
from graith.stats import fmt

REQUIRED_SECTIONS = ("What it does", "Limits")


def sections(text: str) -> dict[str, str]:
    """Level-2 sections of a markdown file, by heading text."""
    out: dict[str, str] = {}
    cur = None
    buf: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if cur is not None:
                out[cur] = "\n".join(buf).strip()
            cur, buf = m.group(1), []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf).strip()
    return out


def card_problems(bundle: Bundle) -> list[str]:
    rel = bundle.manifest.get("card")
    if not isinstance(rel, str):
        return ["no card in the manifest"]
    p = bundle.root / rel
    if not p.is_file():
        return [f"{rel} is missing"]
    secs = sections(p.read_text(encoding="utf-8"))
    probs = []
    for name in REQUIRED_SECTIONS:
        if not secs.get(name, "").strip():
            probs.append(f"{rel} needs a non-empty '## {name}' section")
    return probs


def _rules_text(bundle: Bundle) -> list[tuple[str, list[str]]]:
    from graith.rules import read_rule_file

    out = []
    for rel in bundle.manifest["safety"].get("rules", []) or []:
        try:
            out.append((rel, read_rule_file(bundle.root / rel, rel).rules))
        except Exception as e:  # rendered, not raised: verify reports it
            out.append((rel, [f"(unreadable: {e})"]))
    return out


def evidence_lines(bundle: Bundle, ev: dict[str, Any], rec: dict[str, Any] | None, prefix: str = "") -> list[str]:
    s = ev["seeds"]
    head = (f"### `{ev['id']}`: {ev['env_id']}, seeds {s['first']}–{s['last']} ({s['split']}"
            + (f", {s['owner']}" if s.get("owner") else "") + ")"
            + (", behind the shield" if ev.get("shielded") else ""))
    lines = [head, ""]
    if rec is None:
        lines += [f"Receipt `{ev['results']}` is missing.", ""]
        return lines
    lines += ["| metric | mean ± 95% CI | n | min | max |", "|---|---|---|---|---|"]
    for met in ev["metrics"]:
        sm = rec["metrics"].get(met["name"])
        if not sm:
            continue
        d = int(met.get("digits", 1))
        star = " (headline)" if met["name"] == ev["headline"] else ""
        lines.append(f"| {met['name']}{star} | {fmt(sm, d)} | {sm['n']} | {sm.get('min', 0):.{d}f} "
                     f"| {sm.get('max', 0):.{d}f} |")
    lines.append("")
    origin = rec["origin"]
    if origin == "imported":
        src = rec["imported_from"]
        lines.append(f"Receipt [`{ev['results']}`]({prefix}{ev['results']}), imported from "
                     f"{src['repo']} at `{src['commit'][:7]}` (`{src['file']}`). Not yet re-run by graith"
                     + (f": needs {ev['needs']}." if ev.get("needs") else "."))
    else:
        env = rec.get("environment", {})
        lines.append(f"Receipt [`{ev['results']}`]({prefix}{ev['results']}), written by `graith eval` "
                     f"(graith {env.get('graith', '?')}, Python {env.get('python', '?')}, "
                     f"{env.get('platform', '?')}).")
    tol = "exact per episode" if ev["deterministic"] else f"tolerance {ev.get('tolerance')}"
    lines.append(f"Re-run: `{ev['command']}` ({tol}).")
    refs = ev.get("reference", []) or []
    if refs:
        lines += ["", "Source claims this reproduces or compares with:", ""]
        for r in refs:
            lines.append(f"- {r['label']}: **{r['value']}** ({r['source']})")
    lines.append("")
    return lines


def render(bundle: Bundle, scan_findings: list | None = None, prefix: str = "", where: str | None = None) -> str:
    """The skill card. ``prefix`` is prepended to links into the bundle; ``where``
    is the bundle path used in the commands (default: its name)."""
    m = bundle.manifest
    prose = sections((bundle.root / m["card"]).read_text(encoding="utf-8"))
    pol, tgt, saf = m["policy"], m["target"], m["safety"]
    out = [f"# {m['name']} {m['version']}", "", f"> {m['summary']}", ""]
    target = ", ".join(f"`{e}`" for e in tgt.get("env_ids", [])) or f"robot profile `{tgt.get('profile')}`"
    envelope = ("haud shield **required**" if saf.get("require_shield") else
                ("haud rules (optional)" if saf.get("rules") or saf.get("instance_rules") else "none"))
    out += ["| | |", "|---|---|",
            f"| Policy | `{pol['kind']}`" + (f" ({pol.get('format')})" if pol.get("format") else "") + " |",
            f"| Target | {target} |",
            f"| Safety envelope | {envelope} |",
            f"| Licence | {m['licence']} |",
            f"| Authors | {', '.join(m['authors'])} |",
            f"| Manifest sha256 | `{sha256_bytes(bundle.manifest_bytes)[:16]}…` |", ""]
    out += ["## What it does", "", prose.get("What it does", ""), ""]
    out += ["## When to use it", "", m["when_to_use"], ""]
    out += ["## Evidence", ""]
    evs = m.get("evaluation", []) or []
    if not evs:
        out += ["No evaluation is declared: this skill has no evidence.", ""]
    for ev in evs:
        p = bundle.root / ev["results"]
        rec = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
        out += evidence_lines(bundle, ev, rec, prefix)
    out += ["## Limits", "", prose.get("Limits", ""), ""]
    if scan_findings:
        out += ["What `graith scan` reports about this bundle:", ""]
        for f in scan_findings:
            out.append(f"- **{f.level}** ({f.check}): {f.message}")
        out.append("")
    out += ["## Safety envelope", ""]
    rules = _rules_text(bundle)
    if not rules and not saf.get("instance_rules"):
        out += [f"None. {saf.get('note', '')}".strip(), ""]
    else:
        out.append(f"Shield required at run time: **{'yes' if saf.get('require_shield') else 'no'}**. "
                   f"Unsafe actions: **{saf.get('fallback', 'first_safe')}**.")
        out.append("")
        for rel, rs in rules:
            out += [f"`{rel}`:", "", "```prolog" if rel.endswith(".lp") else "```text", *rs, "```", ""]
        if saf.get("instance_rules"):
            out += [f"Per-task rules: read from `env.{saf['instance_rules']}` after every reset and "
                    "compiled by haud (English through its templates, or ASP).", ""]
        if saf.get("note"):
            out += [saf["note"], ""]
    for name, body in prose.items():
        if name not in REQUIRED_SECTIONS and name not in ("When to use it", "Evidence", "Safety envelope"):
            out += [f"## {name}", "", body, ""]
    out += ["## Reproduce", "", "```bash", "pip install 'graith[run]'"]
    for prov in tgt.get("provider", []):
        out.append(f"pip install '{prov['source']}'")
    sh = saf.get("shield")
    if sh and not any(p["package"] == sh["package"] for p in tgt.get("provider", [])):
        out.append(f"pip install '{sh['source']}'")
    where = where or m["name"]
    out += [f"graith verify {where}", f"graith eval {where}", "```", ""]
    out += ["<details><summary>Files and hashes</summary>", "", "| file | sha256 |", "|---|---|"]
    for rel, digest in sorted(m["files"].items()):
        out.append(f"| `{rel}` | `{digest}` |")
    out += ["", "</details>", ""]
    return "\n".join(out)
