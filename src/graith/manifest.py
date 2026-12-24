"""Manifest schema and semantic checks."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import cache
from importlib import resources
from typing import Any

import jsonschema

from graith import SPEC_VERSION


@dataclass
class Finding:
    level: str  # "error", "warn", "ok", "note"
    check: str
    message: str


@dataclass
class Report:
    subject: str
    findings: list[Finding] = field(default_factory=list)

    def add(self, level: str, check: str, message: str) -> None:
        self.findings.append(Finding(level, check, message))

    def error(self, check: str, message: str) -> None:
        self.add("error", check, message)

    def warn(self, check: str, message: str) -> None:
        self.add("warn", check, message)

    def ok(self, check: str, message: str) -> None:
        self.add("ok", check, message)

    def note(self, check: str, message: str) -> None:
        self.add("note", check, message)

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "error"]

    @property
    def passed(self) -> bool:
        return not self.errors

    def render(self) -> str:
        mark = {"error": "FAIL", "warn": "warn", "ok": " ok ", "note": "note"}
        lines = [f"{self.subject}"]
        for f in self.findings:
            lines.append(f"  [{mark[f.level]}] {f.check}: {f.message}")
        n_err, n_warn = len(self.errors), sum(f.level == "warn" for f in self.findings)
        lines.append(f"  => {'FAILED' if n_err else 'PASSED'} ({n_err} error(s), {n_warn} warning(s))")
        return "\n".join(lines)

    def to_json(self) -> dict[str, Any]:
        return {"subject": self.subject, "passed": self.passed,
                "findings": [f.__dict__ for f in self.findings]}


@cache
def load_schema(name: str = "graith-0.1.schema.json") -> dict[str, Any]:
    text = resources.files("graith").joinpath("schema", name).read_text(encoding="utf-8")
    return json.loads(text)


def schema_errors(manifest: dict[str, Any], schema_name: str = "graith-0.1.schema.json") -> list[str]:
    schema = load_schema(schema_name)
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    out = []
    for err in sorted(validator.iter_errors(manifest), key=lambda e: list(map(str, e.absolute_path))):
        where = "/".join(str(p) for p in err.absolute_path) or "(top)"
        out.append(f"{where}: {err.message}")
    return out


def semantic_errors(m: dict[str, Any]) -> list[str]:
    """Checks a JSON Schema cannot express."""
    errs = []
    if m.get("graith") != SPEC_VERSION:
        errs.append(f"graith = {m.get('graith')!r}: this tool reads format {SPEC_VERSION!r}")
    files = m.get("files", {}) or {}
    pol = m.get("policy", {}) or {}
    must_hash = list(pol.get("files", []))
    for key in ("weights", "prompt", "training"):
        if isinstance(pol.get(key), str):
            must_hash.append(pol[key])
    for key in ("card", "skill_md"):
        if isinstance(m.get(key), str):
            must_hash.append(m[key])
    must_hash += list((m.get("safety") or {}).get("rules", []) or [])
    tgt = m.get("target") or {}
    if tgt.get("kind") == "robot-profile" and isinstance(tgt.get("profile"), str):
        must_hash.append(tgt["profile"])
    ids = set()
    env_ids = set(tgt.get("env_ids", []) or [])
    for ev in m.get("evaluation", []) or []:
        eid = ev.get("id")
        if eid in ids:
            errs.append(f"evaluation id {eid!r} is used twice")
        ids.add(eid)
        if isinstance(ev.get("results"), str):
            must_hash.append(ev["results"])
        if isinstance(ev.get("shield_report"), str):
            must_hash.append(ev["shield_report"])
            if not ev.get("shielded"):
                errs.append(f"evaluation {eid}: shield_report needs shielded = true")
        seeds = ev.get("seeds") or {}
        if isinstance(seeds.get("first"), int) and isinstance(seeds.get("last"), int) \
                and seeds["first"] > seeds["last"]:
            errs.append(f"evaluation {eid}: seeds.first > seeds.last")
        names = [x.get("name") for x in ev.get("metrics", []) or []]
        if len(set(names)) != len(names):
            errs.append(f"evaluation {eid}: duplicate metric names")
        if ev.get("headline") not in names:
            errs.append(f"evaluation {eid}: headline {ev.get('headline')!r} is not one of its metrics")
        if env_ids and ev.get("env_id") not in env_ids:
            errs.append(f"evaluation {eid}: env_id {ev.get('env_id')!r} is not in target.env_ids")
        if not ev.get("deterministic") and "tolerance" not in ev:
            errs.append(f"evaluation {eid}: a non-deterministic evaluation must state its tolerance")
    for rel in must_hash:
        if rel not in files:
            errs.append(f"{rel} is referenced but has no hash in [files]")
    if pol.get("kind") == "sb3-ppo" and pol.get("weights") not in (pol.get("files") or []):
        errs.append("policy.weights must be listed in policy.files")
    saf = m.get("safety") or {}
    if saf.get("require_shield") and not (saf.get("rules") or saf.get("instance_rules")):
        errs.append("safety.require_shield is true but there are no rules and no instance_rules")
    if not saf.get("require_shield") and not saf.get("rules") and not saf.get("instance_rules") \
            and not saf.get("note"):
        errs.append("a skill without a safety envelope must say why in safety.note")
    if re.search(r"\s", str(m.get("name", ""))):
        errs.append("name must not contain spaces")
    return errs
