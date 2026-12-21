---
name: popgen-commute-ppo
description: "Routes one commuter across a congested 7 x 7 city grid to its destination by the deadline, with a PPO policy trained on CPU. Use when an agent must route one traveller through the Popgen/Commute-v0 city, where congestion comes from 250 simulated commuters. Do not use on other maps without re-evaluating: on the held-out city it is worse than a congestion-aware heuristic."
license: "MIT OR Apache-2.0"
compatibility: "Python 3.10+, graith and popgen-gym; CPU only"
metadata:
  graith-spec: "graith/0.1"
  version: "0.1.0"
  policy-kind: "sb3-ppo"
  shield-required: "false"
---

# popgen-commute-ppo

Routes one commuter across a congested 7 x 7 city grid to its destination by the deadline, with a PPO policy trained on CPU.

## When to use it

Use when an agent must route one traveller through the Popgen/Commute-v0 city, where congestion comes from 250 simulated commuters. Do not use on other maps without re-evaluating: on the held-out city it is worse than a congestion-aware heuristic.

## How to run it

This folder is a graith bundle. Check it, then run one episode:

```bash
graith verify .      # files, hashes, rules and receipts are intact
graith scan .        # what the payload can do before it runs
graith run . --env-id Popgen/Commute-v0 --seed 0 --json
```

`graith run` prints one JSON object: the episode return, its length, the declared metrics and, behind the shield, `interventions` (unsafe actions the shield stopped) and `env_violations` (rule breaks the environment itself reported). Use seeds from the development range; the sealed evaluation seeds are for `graith eval` only.

## Safety

No safety envelope. A routing policy in a simulated city: Commute has no hard rules to enforce (lateness and congestion are costs in the reward), and popgen's environment exposes no fact model for haud to predict with. A real vehicle would need an envelope (closed roads, speed limits); none is claimed here.

## Evidence

- `Popgen/Commute-v0`, seeds 1000–1029 (sealed): return 66.0 ± 5.1 (n = 30); receipt `receipts/commute-sealed.json`.
- `Popgen/CommuteHeldout-v0`, seeds 1000–1029 (sealed): return 10.0 ± 31.1 (n = 30); receipt `receipts/commute-heldout.json`.

## Limits

- **Ties in distribution, worse held out.** +3.9 ± 6.1 (p = 0.21) against
  the congestion-aware heuristic on popgen's sealed seeds; −25.6 ± 32.6
  (p = 0.12) on the held-out city.
- In distribution the privileged oracle (74.5 ± 2.2) is still ahead of both
  the policy and the heuristic.
- The held-out city (9 × 9 grid, side streets removed, more commuters, a
  different rush) drops it to 10.0 ± 31.1 and it misses the deadline far
  more often. Treat any new map as untested.
- One trained seed only; no confidence over training runs.
- Simulation only. Nothing here has driven a vehicle or a robot, and there is
  no safety envelope (see below).
