"""``graith verify``: is this bundle complete, intact and self-consistent?

Checks, in order: manifest schema; semantic rules; every file hashed and
every hash matching; no unlisted files; haud rules parse; every declared
evaluation has a receipt that matches it, and a valid haud run report that
matches it when it names one; the skill card and SKILL.md are
present and well-formed; signatures, if any.
"""

from __future__ import annotations

import json
from pathlib import Path

from graith import MANIFEST
from graith.bundle import Bundle
from graith.card import card_problems
from graith.hashing import bundle_files, sha256_file
from graith.manifest import Report, schema_errors, semantic_errors
from graith.receipts import load_receipt, receipt_problems
from graith.rules import RuleSyntaxError, check_rule_file, read_rule_file
from graith.skillmd import skill_md_problems


def verify(bundle: Bundle, pubkeys: list[str] | None = None, require_signature: bool = False) -> Report:
    m = bundle.manifest
    rep = Report(f"{bundle.label} ({bundle.archive or bundle.root})")

    errs = schema_errors(m)
    for e in errs:
        rep.error("schema", e)
    if not errs:
        rep.ok("schema", "manifest matches graith/0.1")
    sem = semantic_errors(m)
    for e in sem:
        rep.error("manifest", e)
    if errs:
        return rep  # later checks assume the shape is right

    # -- hashes
    files = m.get("files", {})
    present = bundle_files(bundle.root)
    bad = 0
    for rel in present:
        p = bundle.root / rel
        if p.is_symlink():
            rep.error("files", f"{rel} is a symbolic link; bundles hold regular files only")
            bad += 1
        elif rel not in files:
            rep.error("files", f"{rel} is in the bundle but not in [files]")
            bad += 1
    for rel, digest in files.items():
        p = bundle.root / rel
        if not p.is_file():
            rep.error("files", f"{rel} is listed in [files] but missing")
            bad += 1
        elif not p.is_symlink() and sha256_file(p) != digest:
            rep.error("files", f"{rel}: sha256 does not match [files] (modified after locking?)")
            bad += 1
    if not bad:
        rep.ok("files", f"{len(files)} file(s), every sha256 matches, nothing unlisted")

    # -- safety rules
    saf = m["safety"]
    for rel in saf.get("rules", []) or []:
        p = bundle.root / rel
        if not p.is_file():
            continue  # reported above
        try:
            rf = read_rule_file(p, rel)
        except (RuleSyntaxError, UnicodeDecodeError) as e:
            rep.error("rules", str(e))
            continue
        rerr, notes = check_rule_file(rf)
        for e in rerr:
            rep.error("rules", e)
        for n in notes:
            rep.note("rules", n)
        if not rerr:
            rep.ok("rules", f"{rel}: {len(rf.rules)} {rf.kind} rule(s) parse")
    if saf.get("instance_rules"):
        rep.note("rules", f"per-task rules are read from env.{saf['instance_rules']} after each reset "
                          "and compiled by haud at run time")
    if not saf.get("rules") and not saf.get("instance_rules"):
        rep.warn("safety", f"no safety envelope: {saf.get('note', 'no reason given')}")

    # -- receipts
    evs = m.get("evaluation", []) or []
    if not evs:
        rep.warn("receipts", "no [[evaluation]]: this skill ships without evidence")
    for ev in evs:
        p = bundle.root / ev["results"]
        if not p.is_file():
            rep.error("receipts", f"{ev['id']}: receipt {ev['results']} is missing")
            continue
        try:
            rec = load_receipt(bundle, ev)
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            rep.error("receipts", f"{ev['id']}: {ev['results']} is not valid JSON: {e}")
            continue
        probs = receipt_problems(bundle, ev, rec)
        for pr in probs:
            rep.error("receipts", f"{ev['id']}: {pr}")
        if not probs:
            origin = rec["origin"]
            n = len(rec["episodes"])
            rep.ok("receipts", f"{ev['id']}: {n} episode(s) on {ev['env_id']}, seeds "
                               f"{ev['seeds']['first']}-{ev['seeds']['last']} ({ev['seeds']['split']}), "
                               f"origin {origin}")
            if origin == "imported":
                rep.note("receipts", f"{ev['id']}: imported from {rec['imported_from']['repo']} "
                                     f"{rec['imported_from']['file']}; not yet re-run by graith eval")
        if ev.get("shield_report"):
            _check_shield_report(bundle, ev, rep)

    # -- card and SKILL.md
    for msg in card_problems(bundle):
        rep.error("card", msg)
    if not card_problems(bundle):
        rep.ok("card", f"{m['card']} has 'What it does' and 'Limits'")
    sk = skill_md_problems(bundle)
    for msg in sk:
        rep.error("skill_md", msg)
    if not sk:
        rep.ok("skill_md", f"{m['skill_md']} frontmatter names the skill and says when to use it")

    # -- signatures
    from graith.sign import verify_signatures

    verify_signatures(bundle, rep, pubkeys or [], require_signature)
    return rep


def _check_shield_report(bundle: Bundle, ev: dict, rep: Report) -> None:
    from graith import shield_report

    rel = ev["shield_report"]
    if not (bundle.root / rel).is_file():
        rep.error("shield_report", f"{ev['id']}: shield report {rel} is missing")
        return
    try:
        sr = shield_report.load(bundle, ev)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        rep.error("shield_report", f"{ev['id']}: {rel} is not valid JSON: {e}")
        return
    probs = shield_report.format_problems(sr)
    if probs:
        rep.error("shield_report", f"{ev['id']}: {rel} is not a valid haud/report-0.1 report: " + "; ".join(probs))
        return
    errs, notes = shield_report.envelope_problems(bundle, ev, sr)
    for e in errs:
        rep.error("shield_report", f"{ev['id']}: {e}")
    for n in notes:
        rep.note("shield_report", f"{ev['id']}: {n}")
    if not errs:
        t = sr["totals"]
        rep.ok("shield_report", f"{ev['id']}: {rel}: {len(sr['rules'])} rule(s), {t['episodes']} episode(s), "
                                f"{t['interventions']} intervention(s), {t['violations']} shield-seen and "
                                f"{t['env_violations']} environment-flagged violation(s)")


def verify_path(path: str | Path, **kw) -> Report:
    from graith.bundle import BundleError, open_bundle

    try:
        b = open_bundle(path)
    except BundleError as e:
        rep = Report(str(path))
        rep.error("open", str(e))
        return rep
    try:
        return verify(b, **kw)
    finally:
        b.close()


__all__ = ["MANIFEST", "verify", "verify_path"]
