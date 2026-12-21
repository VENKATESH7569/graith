"""``graith scan``: what could this skill do when it runs?

A pre-run review, read from the bundle without importing or executing
anything in it. Findings have three levels:

- ``high``: unsafe to run as is (pickled payloads, which execute code when
  loaded; an LLM planner whose model is not pinned; a shield that is
  required but has nothing to enforce). ``graith run`` refuses these
  unless ``--force``.
- ``review``: runs code or reaches out, so read it first (a ``callable``
  or ``scripted`` entry point; a model endpoint off this machine; a policy
  the shield cannot see).
- ``info``: worth knowing (no safety envelope, unsigned receipts, imported
  receipts not yet re-run).
"""

from __future__ import annotations

import ast
import struct
import zipfile
from pathlib import Path
from urllib.parse import urlparse

from graith.bundle import Bundle
from graith.manifest import Finding

PICKLE_SUFFIXES = {".pkl", ".pickle", ".pt", ".pth", ".joblib", ".ckpt", ".bin"}
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
RISKY_CALLS = {"eval", "exec", "compile", "__import__", "system", "popen", "Popen", "run", "call",
               "check_output", "urlopen", "request", "socket", "connect", "rmtree", "remove", "unlink"}


def _npy_has_objects(data: bytes) -> bool:
    if not data.startswith(b"\x93NUMPY"):
        return False
    major = data[6]
    if major == 1:
        hlen = struct.unpack("<H", data[8:10])[0]
        header = data[10:10 + hlen]
    else:
        hlen = struct.unpack("<I", data[8:12])[0]
        header = data[12:12 + hlen]
    return b"'|O'" in header or b'"|O"' in header


def payload_pickle_risk(path: Path) -> str | None:
    """Why loading ``path`` could run code, or None."""
    suf = path.suffix.lower()
    if suf in PICKLE_SUFFIXES:
        return f"{suf} files are usually pickles, which run code when loaded"
    if suf == ".npy":
        return "object arrays (pickled)" if _npy_has_objects(path.read_bytes()[:4096]) else None
    if suf in (".npz", ".zip"):
        try:
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    name = info.filename
                    if name.endswith(".npy") and _npy_has_objects(z.read(name)[:4096]):
                        return f"{name} inside holds object arrays (pickled)"
                    if name.endswith((".pkl", ".pth", ".pt")) or name in ("data", "data.pkl"):
                        return f"{name} inside is pickled (Stable-Baselines3 zips load with pickle)"
        except zipfile.BadZipFile:
            return "not a readable zip archive"
    return None


def _python_calls(path: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return ["(does not parse)"]
    seen = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else None)
            if name in RISKY_CALLS:
                seen.add(name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for mod in mods:
                if mod.split(".")[0] in ("subprocess", "socket", "requests", "urllib", "http", "shutil", "ctypes"):
                    seen.add(f"import {mod}")
    return sorted(seen)


def scan(bundle: Bundle) -> list[Finding]:
    m = bundle.manifest
    out: list[Finding] = []
    pol = m.get("policy", {})
    kind = pol.get("kind")
    files = m.get("files", {})

    # Payload files that execute code when loaded.
    for rel in sorted(files):
        p = bundle.root / rel
        if p.is_file():
            why = payload_pickle_risk(p)
            if why:
                out.append(Finding("high", "pickle", f"{rel}: {why}"))

    # Code entry points.
    if kind in ("callable", "scripted"):
        entry = pol.get("entry", "")
        module = entry.split(":")[0]
        local = []
        for d in pol.get("python_path", []) or []:
            cand = bundle.root / d / (module.replace(".", "/") + ".py")
            if cand.is_file():
                local.append(cand)
        if local:
            for c in local:
                rel = c.relative_to(bundle.root).as_posix()
                calls = _python_calls(c)
                extra = (f"; it uses {', '.join(calls)}" if calls
                         else "; no process, network or file-deletion calls found")
                out.append(Finding("review", "code", f"{kind} policy runs Python from the bundle ({rel}){extra}"))
        else:
            provs = {p.get("import", "").split(".")[0]: p for p in m.get("target", {}).get("provider", [])}
            prov = provs.get(module.split(".")[0])
            pin = f" pinned as {prov['source']}" if prov else " NOT pinned by any [target.provider]"
            level = "review" if prov else "high"
            out.append(Finding(level, "code", f"{kind} policy runs {entry} from an installed package{pin}"))
    if kind == "sb3-ppo" and pol.get("format") == "sb3-zip":
        out.append(Finding("high", "pickle", "sb3-zip payloads are loaded with pickle; export to npz-mlp"))

    # LLM planners.
    if kind == "llm-planner":
        if not pol.get("model_sha256"):
            out.append(Finding("high", "model", "the model is not pinned by sha256"))
        host = urlparse(pol.get("endpoint", "")).hostname or ""
        if host not in LOOPBACK:
            out.append(Finding("review", "network", f"observations and task text are sent to {host or '?'}, "
                                                    "off this machine"))
        else:
            out.append(Finding("info", "network", f"needs a local model server at {pol.get('endpoint')}; "
                                                  "graith cannot check that the server loads the pinned file"))
    if kind == "lerobot":
        out.append(Finding("review", "target", "lerobot policies are specified but not exercised by graith 0.1"))

    # Safety envelope.
    saf = m.get("safety", {})
    has_rules = bool(saf.get("rules") or saf.get("instance_rules"))
    if saf.get("require_shield") and not has_rules:
        out.append(Finding("high", "safety", "the shield is required but has no rules"))
    if not has_rules:
        out.append(Finding("info", "safety", f"no safety envelope: {saf.get('note', 'no reason given')}"))
    elif not saf.get("require_shield"):
        out.append(Finding("review", "safety", "rules are included but the shield is optional at run time"))
    if saf.get("instance_rules"):
        out.append(Finding("info", "safety", f"part of the envelope comes from the environment at run time "
                                             f"(env.{saf['instance_rules']}); the shield trusts that source"))

    # Providers.
    for prov in m.get("target", {}).get("provider", []):
        src = prov.get("source", "")
        if src.startswith("git+") and "@" not in src.split("//", 1)[-1]:
            out.append(Finding("high", "provider", f"{prov['package']} installs from git without a commit pin"))

    # Evidence.
    sig = bundle.root / "signatures"
    if not (sig.is_dir() and any(sig.glob("*.json"))):
        out.append(Finding("info", "signature", "receipts are not signed"))
    return out


def render(bundle: Bundle, findings: list[Finding]) -> str:
    order = {"high": 0, "review": 1, "info": 2}
    lines = [f"{bundle.label}: {len(findings)} finding(s)"]
    for f in sorted(findings, key=lambda f: order.get(f.level, 3)):
        lines.append(f"  [{f.level:6}] {f.check}: {f.message}")
    n_high = sum(f.level == "high" for f in findings)
    lines.append(f"  => {'BLOCKED' if n_high else 'no high findings'}")
    return "\n".join(lines)
