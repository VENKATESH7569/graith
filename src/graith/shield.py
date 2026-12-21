"""Put a bundle's safety envelope in front of an environment (haud)."""

from __future__ import annotations

from graith.bundle import Bundle
from graith.envs import resolve
from graith.rules import read_rule_file


class ShieldUnavailable(RuntimeError):
    pass


def static_rules(bundle: Bundle) -> list[str]:
    out: list[str] = []
    for rel in bundle.manifest["safety"].get("rules", []) or []:
        out += read_rule_file(bundle.path(rel), rel).rules
    return out


def wrap(bundle: Bundle, env):
    """``env`` behind haud's ``ShieldWrapper`` with the bundle's rules.

    Rules from ``safety.instance_rules`` are read from the environment after
    every reset and compiled together with the static rules, so a shield
    built once follows each task instance's own constraints.
    """
    try:
        import haud
        from haud.rules import compile_rules
    except ImportError as e:
        raise ShieldUnavailable(
            "this skill's safety envelope needs haud: pip install "
            f"'{(bundle.manifest['safety'].get('shield') or {}).get('source', 'haud')}'"
        ) from e

    saf = bundle.manifest["safety"]
    base = static_rules(bundle)
    fallback = saf.get("fallback", "first_safe")
    on_unsafe = "block" if fallback == "block" else "replace"
    fb = "first_safe" if fallback == "block" else fallback
    inst = saf.get("instance_rules")

    class EnvelopeShield(haud.ShieldWrapper):
        def reset(self, *, seed=None, options=None):
            obs, info = super().reset(seed=seed, options=options)
            if inst:
                extra = resolve(self.env, inst) or []
                self.rules = compile_rules(base + list(extra), strict=True)
                info["haud"]["rules"] = list(self.rules.asp)
            return obs, info

    return EnvelopeShield(env, base, on_unsafe=on_unsafe, fallback=fb)
