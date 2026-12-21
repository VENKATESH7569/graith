"""SKILL.md: the agent-readable face of a bundle.

Every bundle carries a ``SKILL.md`` in the Agent Skills format: YAML
frontmatter with ``name`` and a ``description`` that says what the skill does
and when to use it, then instructions. An LLM agent that drives a robot (or a
simulator) can discover the skill, decide when to invoke it, and invoke it
through ``graith run``. ``graith skill-md`` writes it from the manifest, the
card and the receipts, so it cannot drift from the evidence.
"""

from __future__ import annotations

import json
import re

from graith import SPEC
from graith.bundle import Bundle
from graith.card import sections
from graith.stats import fmt

MAX_DESCRIPTION = 1024


def parse_frontmatter(text: str) -> dict | None:
    """The frontmatter of a SKILL.md as a flat dict (``metadata`` nested), or None."""
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end < 0:
        return None
    out: dict = {}
    parent = None
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^(\s*)([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            return None
        indent, key, val = m.groups()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        if indent and parent is not None:
            out[parent][key] = val
        elif val == "":
            out[key], parent = {}, key
        else:
            out[key], parent = val, None
    return out


def skill_md_problems(bundle: Bundle) -> list[str]:
    rel = bundle.manifest.get("skill_md")
    if not isinstance(rel, str):
        return ["no skill_md in the manifest"]
    p = bundle.root / rel
    if not p.is_file():
        return [f"{rel} is missing"]
    fm = parse_frontmatter(p.read_text(encoding="utf-8"))
    if fm is None:
        return [f"{rel} has no YAML frontmatter between '---' lines"]
    probs = []
    if fm.get("name") != bundle.name:
        probs.append(f"{rel}: frontmatter name {fm.get('name')!r} != manifest name {bundle.name!r}")
    desc = fm.get("description", "")
    if not isinstance(desc, str) or not desc.strip():
        probs.append(f"{rel}: frontmatter needs a description")
    else:
        if len(desc) > MAX_DESCRIPTION:
            probs.append(f"{rel}: description is {len(desc)} characters (at most {MAX_DESCRIPTION})")
        if "use when" not in desc.lower():
            probs.append(f"{rel}: description should say when to use the skill ('Use when ...')")
    return probs


def _yaml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def render(bundle: Bundle) -> str:
    m = bundle.manifest
    pol, tgt, saf = m["policy"], m["target"], m["safety"]
    desc = f"{m['summary'].rstrip('.')}. {m['when_to_use']}"
    providers = ", ".join(p["package"] for p in tgt.get("provider", []))
    env_ids = tgt.get("env_ids", [])
    first_env = env_ids[0] if env_ids else "ENV_ID"
    prose = sections((bundle.root / m["card"]).read_text(encoding="utf-8"))
    compat = f"Python 3.10+, graith and {providers}; CPU only" if providers else "Python 3.10+ and graith"
    out = [
        "---",
        f"name: {m['name']}",
        f"description: {_yaml_str(desc[:MAX_DESCRIPTION])}",
        f"license: {_yaml_str(m['licence'])}",
        f"compatibility: {_yaml_str(compat)}",
        "metadata:",
        f"  graith-spec: {_yaml_str(SPEC)}",
        f"  version: {_yaml_str(m['version'])}",
        f"  policy-kind: {_yaml_str(pol['kind'])}",
        f"  shield-required: {_yaml_str(str(bool(saf.get('require_shield'))).lower())}",
        "---",
        "",
        f"# {m['name']}",
        "",
        m["summary"],
        "",
        "## When to use it",
        "",
        m["when_to_use"],
        "",
        "## How to run it",
        "",
        "This folder is a graith bundle. Check it, then run one episode:",
        "",
        "```bash",
        "graith verify .      # files, hashes, rules and receipts are intact",
        "graith scan .        # what the payload can do before it runs",
        f"graith run . --env-id {first_env} --seed 0 --json",
        "```",
        "",
        "`graith run` prints one JSON object: the episode return, its length, the declared metrics "
        "and, behind the shield, `interventions` (unsafe actions the shield stopped) and "
        "`env_violations` (rule breaks the environment itself reported). Use seeds from the "
        "development range; the sealed evaluation seeds are for `graith eval` only.",
        "",
        "## Safety",
        "",
    ]
    if saf.get("rules") or saf.get("instance_rules"):
        out.append(("The haud shield is required: `graith run` will not start without it. "
                    if saf.get("require_shield") else "haud rules are included; the shield is optional. ")
                   + f"Unsafe actions are handled by `{saf.get('fallback', 'first_safe')}`. "
                   "See the skill card for the rules.")
    else:
        out.append(f"No safety envelope. {saf.get('note', '')}".strip())
    out += ["", "## Evidence", ""]
    for ev in m.get("evaluation", []) or []:
        p = bundle.root / ev["results"]
        if not p.is_file():
            continue
        rec = json.loads(p.read_text(encoding="utf-8"))
        head = rec["metrics"].get(ev["headline"])
        met = next(x for x in ev["metrics"] if x["name"] == ev["headline"])
        if head:
            s = ev["seeds"]
            out.append(f"- `{ev['env_id']}`, seeds {s['first']}–{s['last']} ({s['split']}): "
                       f"{ev['headline']} {fmt(head, int(met.get('digits', 1)))} (n = {head['n']}); "
                       f"receipt `{ev['results']}`.")
    out += ["", "## Limits", "", prose.get("Limits", ""), ""]
    return "\n".join(out)
