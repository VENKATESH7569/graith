"""A tiny deterministic environment for graith's tests: ``GraithTest/Line-v0``.

A robot on cells 0..6 starts at ``seed % 3`` and must reach cell 6. Actions:
0 = left, 1 = right, 2 = stay. Cell 3 is a hazard: entering it sets
``info["violation"]`` (the episode goes on). Reward -0.1 per step, +1 on
arrival; 20 steps at most. The world has the copy/step/facts/done protocol haud's
WorldAdapter reads, so the shield can predict the next state exactly.
"""

from __future__ import annotations

import gymnasium as gym
import numpy as np
from gymnasium import spaces

GOAL, HAZARD, HORIZON = 6, 3, 20


class LineWorld:
    n_actions = 3
    action_names = ["move(left)", "move(right)", "stay(here)"]

    def __init__(self, pos: int = 0, t: int = 0):
        self.pos, self.t = pos, t

    @property
    def done(self):
        return self.pos == GOAL

    def copy(self):
        return LineWorld(self.pos, self.t)

    def step(self, a: int):
        self.pos = max(0, min(GOAL, self.pos + {0: -1, 1: 1, 2: 0}[int(a)]))
        self.t += 1
        return self

    def facts(self):
        return [f"at({self.pos})"]

    def describe(self):
        return f"A robot at cell {self.pos} of 0..{GOAL} must reach cell {GOAL}. Never enter cell {HAZARD}."

    def action_index(self, name):
        return self.action_names.index(name) if name in self.action_names else None

    def constraints(self):
        return [":- at(3)."]


class LineEnv(gym.Env):
    def __init__(self, noisy: bool = False):
        self.observation_space = spaces.Box(0.0, 1.0, shape=(1,), dtype=np.float32)
        self.action_space = spaces.Discrete(3)
        self.world = LineWorld()
        self.noisy = noisy

    def _obs(self):
        return np.array([self.world.pos / GOAL], dtype=np.float32)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.world = LineWorld(pos=(seed or 0) % 3)
        return self._obs(), {"pos": self.world.pos, "violation": False, "action_mask": np.ones(3, dtype=np.int8)}

    def step(self, action):
        self.world.step(action)
        done = self.world.pos == GOAL
        r = -0.1 + (1.0 if done else 0.0)
        if self.noisy:
            r += float(self.np_random.normal(0, 0.01))
        info = {"pos": self.world.pos, "violation": self.world.pos == HAZARD, "arrived": done,
                "action_mask": np.ones(3, dtype=np.int8)}
        return self._obs(), r, done, self.world.t >= HORIZON, info


def register():
    for eid, kw in (("GraithTest/Line-v0", {}), ("GraithTest/NoisyLine-v0", {"noisy": True})):
        if eid not in gym.registry:
            gym.register(id=eid, entry_point="graith_testenv:LineEnv", kwargs=kw)


register()
