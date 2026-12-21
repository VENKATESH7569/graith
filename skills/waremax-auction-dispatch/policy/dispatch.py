"""Order-to-robot dispatching with waremax's busy-aware auction heuristic.

Each decision, the simulator offers one pickup task and every robot bids its
estimated time to reach it; with ``consider_busy_robots`` (on in the -v1
scenarios) a busy robot bids its time to finish its current job and then
reach the pickup, and if it wins the task waits for it. The heuristic itself
runs inside the waremax simulator (Rust); this module only asks for it, so
the skill is fully defined by the pinned waremax-gym build and the heuristic
name below.

graith protocol: ``delegates = True`` and ``step(env)``, because the
simulator's own controller makes the decision rather than returning an
action. A delegating policy cannot be put behind a haud shield.
"""

from __future__ import annotations

HEURISTICS = ("auction", "nearest_robot", "least_busy", "round_robin", "workload_balanced")


class Dispatcher:
    delegates = True

    def __init__(self, heuristic: str = "auction"):
        if heuristic not in HEURISTICS:
            raise ValueError(f"unknown waremax heuristic {heuristic!r}; known: {HEURISTICS}")
        self.heuristic = heuristic

    def reset(self, env, seed):
        pass

    def step(self, env):
        # env.unwrapped is waremax_gym.env.WaremaxAllocEnv; step_heuristic returns what step returns.
        return env.unwrapped.step_heuristic(self.heuristic)


def make_policy(heuristic: str = "auction") -> Dispatcher:
    return Dispatcher(heuristic)
