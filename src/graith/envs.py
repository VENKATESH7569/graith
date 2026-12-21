"""Targets: make the declared environment and fingerprint its spaces."""

from __future__ import annotations

import hashlib
import importlib
import json
from importlib import metadata
from typing import Any

from graith.bundle import Bundle


class TargetError(RuntimeError):
    pass


def import_providers(bundle: Bundle) -> dict[str, str]:
    """Import every provider module (registering its env IDs). Returns the
    installed version of each provider package."""
    versions = {}
    for prov in bundle.manifest["target"].get("provider", []):
        mod = prov.get("import")
        if mod:
            try:
                importlib.import_module(mod)
            except ImportError as e:
                raise TargetError(
                    f"provider {prov['package']} is not installed ({e}). Install it with:\n"
                    f"  pip install '{prov['source']}'"
                ) from e
        try:
            versions[prov["package"]] = metadata.version(prov["package"])
        except metadata.PackageNotFoundError:
            versions[prov["package"]] = "not installed"
    return versions


def make_env(bundle: Bundle, env_id: str):
    import gymnasium as gym

    tgt = bundle.manifest["target"]
    if tgt["kind"] != "gymnasium":
        raise TargetError(f"target kind {tgt['kind']!r} cannot be run by graith 0.1 (gymnasium only)")
    if env_id not in tgt["env_ids"]:
        raise TargetError(f"{env_id} is not a declared target of {bundle.label}: {tgt['env_ids']}")
    import_providers(bundle)
    try:
        return gym.make(env_id)
    except gym.error.Error as e:
        raise TargetError(f"cannot make {env_id}: {e}") from e


def describe_space(space) -> Any:
    """A canonical, JSON-able description of a Gymnasium space."""
    from gymnasium import spaces

    if isinstance(space, spaces.Box):
        import numpy as np

        def digest(a):
            return hashlib.sha256(np.ascontiguousarray(a, dtype=np.float64).tobytes()).hexdigest()[:16]

        return {"type": "Box", "shape": list(space.shape), "dtype": str(space.dtype),
                "low": digest(space.low), "high": digest(space.high)}
    if isinstance(space, spaces.Discrete):
        return {"type": "Discrete", "n": int(space.n), "start": int(space.start)}
    if isinstance(space, spaces.MultiBinary):
        return {"type": "MultiBinary", "n": [int(x) for x in (space.n if hasattr(space.n, '__iter__') else [space.n])]}
    if isinstance(space, spaces.MultiDiscrete):
        return {"type": "MultiDiscrete", "nvec": [int(x) for x in space.nvec.ravel()],
                "shape": list(space.nvec.shape)}
    if isinstance(space, spaces.Dict):
        return {"type": "Dict", "spaces": {k: describe_space(v) for k, v in sorted(space.spaces.items())}}
    if isinstance(space, spaces.Tuple):
        return {"type": "Tuple", "spaces": [describe_space(s) for s in space.spaces]}
    return {"type": type(space).__name__, "repr": repr(space)}


def fingerprint(env) -> dict[str, str]:
    """``observation``, ``action`` (readable) and ``sha256`` of both spaces."""
    desc = {"observation": describe_space(env.observation_space), "action": describe_space(env.action_space)}
    digest = hashlib.sha256(json.dumps(desc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"observation": str(env.observation_space), "action": str(env.action_space), "sha256": digest}


def check_spaces(bundle: Bundle, env) -> None:
    want = bundle.manifest["target"]["spaces"]["sha256"]
    got = fingerprint(env)
    if got["sha256"] != want:
        raise TargetError(
            f"space fingerprint mismatch for {env.spec.id if env.spec else env}: bundle {want[:12]}…, "
            f"installed environment {got['sha256'][:12]}… ({got['observation']} / {got['action']}). "
            "The provider package is not the version this skill was built for."
        )


def resolve(obj, path: str, call: bool = True):
    """Follow an attribute path such as ``unwrapped.world.constraints``. With
    ``call``, call the last attribute if it is a method that takes no arguments."""
    for part in path.split("."):
        obj = getattr(obj, part)
    if call and callable(obj) and not isinstance(obj, type) and _no_args(obj):
        return obj()
    return obj


def _no_args(fn) -> bool:
    import inspect

    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return True  # builtins (PyO3 methods) usually have no introspectable signature
    return all(p.default is not p.empty or p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD)
               for p in sig.parameters.values())
