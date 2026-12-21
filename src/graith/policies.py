"""Load a bundle's policy payload.

Every loaded policy follows one protocol (``docs/spec.md#policy-interface``)::

    policy.reset(env, seed)            # env is the unwrapped environment
    action = policy.act(env, obs, info) # an int, or None to end the episode

A policy that drives a simulator's own controller instead of choosing an
action sets ``delegates = True`` and implements ``step(env)``, which returns
what ``env.step`` returns. The shield cannot judge such a step, so graith
refuses to run a delegating policy when the bundle requires a shield.
"""

from __future__ import annotations

import importlib
import sys
from typing import Any

from graith.bundle import Bundle
from graith.envs import resolve


class PolicyError(RuntimeError):
    pass


def _get(d: dict, path: str):
    for part in path.split("."):
        d = d[part]
    return d


class NpzMlpPolicy:
    """An MLP actor exported as NumPy arrays: ``n_layers``, ``w{i}``, ``b{i}``.
    Greedy (argmax over logits), optionally masked by an ``info`` entry."""

    delegates = False

    def __init__(self, path, activation: str = "tanh", mask: str = "none"):
        import numpy as np

        data = np.load(path, allow_pickle=False)
        n = int(data["n_layers"])
        self.weights = [(data[f"w{i}"], data[f"b{i}"]) for i in range(n)]
        self.act_fn = np.tanh if activation == "tanh" else (lambda x: np.maximum(x, 0.0))
        self.mask = None if mask in (None, "none") else mask.split(".", 1)[1]
        self.np = np

    def reset(self, env, seed):
        pass

    def logits(self, obs):
        x = self.np.asarray(obs, dtype=self.np.float32)
        for i, (w, b) in enumerate(self.weights):
            x = x @ w.T + b
            if i < len(self.weights) - 1:
                x = self.act_fn(x)
        return x

    def act(self, env, obs, info):
        z = self.logits(obs)
        if self.mask is not None:
            valid = self.np.asarray(_get(info, self.mask), dtype=bool)
            z = self.np.where(valid, z, -self.np.inf)
        return int(self.np.argmax(z))


class _EntryPolicy:
    """Adapts an object from a ``callable``/``scripted`` entry point."""

    def __init__(self, obj):
        self.obj = obj
        self.delegates = bool(getattr(obj, "delegates", False))
        if not self.delegates and not hasattr(obj, "act"):
            raise PolicyError(f"{type(obj).__name__} has no act(env, obs, info) and does not delegate")
        if self.delegates and not hasattr(obj, "step"):
            raise PolicyError(f"{type(obj).__name__} sets delegates = True but has no step(env)")

    def reset(self, env, seed):
        if hasattr(self.obj, "reset"):
            self.obj.reset(env, seed)

    def act(self, env, obs, info):
        a = self.obj.act(env, obs, info)
        return None if a is None else int(a)

    def step(self, env):
        return self.obj.step(env)


class LLMPlannerPolicy:
    """Asks an OpenAI-compatible model for a whole plan at reset, then plays
    it one skill per step (``None`` when the plan runs out). Uses haud's
    plan parser and HTTP client."""

    delegates = False

    def __init__(self, bundle: Bundle, pol: dict[str, Any]):
        try:
            from haud.llm import OpenAIChat
        except ImportError as e:
            raise PolicyError("llm-planner policies need haud installed") from e
        try:
            import tomllib
        except ModuleNotFoundError:  # pragma: no cover
            import tomli as tomllib
        prompt = tomllib.loads(bundle.path(pol["prompt"]).read_text(encoding="utf-8"))
        self.system, self.user = prompt["system"], prompt["user"]
        self.chat = OpenAIChat(pol["endpoint"], model=pol["model"], temperature=pol.get("temperature", 0.0),
                               max_tokens=pol.get("max_tokens", 512), seed=pol.get("seed", 0))
        self.pol = pol
        self.plan: list[int] = []
        self.log: list[dict] = []

    def reset(self, env, seed):
        from haud.planner import parse_plan

        task = resolve(env, self.pol["task_text"].removeprefix("unwrapped."))
        index = resolve(env, self.pol["action_index"].removeprefix("unwrapped."), call=False)
        reply = self.chat.complete(self.system, self.user.replace("{task}", str(task)))
        actions, unknown = parse_plan(reply.text, index)
        self.plan = list(actions)
        self.log.append({"seed": seed, "reply": reply.text, "unknown": unknown, "seconds": round(reply.seconds, 3)})

    def act(self, env, obs, info):
        return self.plan.pop(0) if self.plan else None


def load_policy(bundle: Bundle) -> Any:
    pol = bundle.manifest["policy"]
    kind = pol["kind"]
    if kind == "sb3-ppo":
        if pol["format"] != "npz-mlp":
            raise PolicyError("graith 0.1 runs sb3-ppo payloads exported as npz-mlp only (sb3-zip loads pickles)")
        return NpzMlpPolicy(bundle.path(pol["weights"]), pol.get("activation", "tanh"), pol.get("mask", "none"))
    if kind in ("callable", "scripted"):
        for d in pol.get("python_path", []) or []:
            p = str(bundle.path(d))
            if p not in sys.path:
                sys.path.insert(0, p)
        mod_name, attr = pol["entry"].split(":")
        try:
            obj = importlib.import_module(mod_name)
        except ImportError as e:
            raise PolicyError(f"cannot import {mod_name}: {e}") from e
        for part in attr.split("."):
            obj = getattr(obj, part)
        made = obj(**(pol.get("options") or {}))
        return _EntryPolicy(made)
    if kind == "llm-planner":
        return LLMPlannerPolicy(bundle, pol)
    if kind == "lerobot":
        raise PolicyError("lerobot policies are part of graith/0.1 but graith 0.1 cannot run them yet "
                          "(see ROADMAP.md)")
    raise PolicyError(f"unknown policy kind {kind!r}")
