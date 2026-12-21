---
name: waremax-auction-dispatch
description: "Assigns warehouse pickup orders to a mixed-speed robot fleet with a busy-aware auction, the strongest of waremax's built-in dispatch heuristics. Use when an agent must dispatch orders to robots in a waremax -v1 mixed-fleet scenario and needs a fast, deterministic, receipted baseline. Do not use when the best service level matters more than speed: a rollout over the simulator beats it by 4 to 9 points."
license: "MIT OR Apache-2.0"
compatibility: "Python 3.10+, graith and waremax-gym; CPU only"
metadata:
  graith-spec: "graith/0.1"
  version: "0.1.0"
  policy-kind: "callable"
  shield-required: "false"
---

# waremax-auction-dispatch

Assigns warehouse pickup orders to a mixed-speed robot fleet with a busy-aware auction, the strongest of waremax's built-in dispatch heuristics.

## When to use it

Use when an agent must dispatch orders to robots in a waremax -v1 mixed-fleet scenario and needs a fast, deterministic, receipted baseline. Do not use when the best service level matters more than speed: a rollout over the simulator beats it by 4 to 9 points.

## How to run it

This folder is a graith bundle. Check it, then run one episode:

```bash
graith verify .      # files, hashes, rules and receipts are intact
graith scan .        # what the payload can do before it runs
graith run . --env-id Waremax/MixedFleetTight-v1 --seed 0 --json
```

`graith run` prints one JSON object: the episode return, its length, the declared metrics and, behind the shield, `interventions` (unsafe actions the shield stopped) and `env_violations` (rule breaks the environment itself reported). Use seeds from the development range; the sealed evaluation seeds are for `graith eval` only.

## Safety

No safety envelope. A dispatcher assigns orders to robots; it does not move them. Paths, congestion and collisions are handled inside the waremax simulator, and the decision is made by the simulator's own controller, which a haud shield cannot see. Rules over assignments (for example, a robot barred from a zone) are a roadmap item.

## Evidence

- `Waremax/MixedFleetTight-v1`, seeds 1000–1029 (sealed): service_level_pct 75.5 ± 3.7 (n = 30); receipt `receipts/mixedfleet-tight.json`.
- `Waremax/MixedFleetUrgent-v1`, seeds 1000–1029 (sealed): service_level_pct 91.3 ± 2.5 (n = 30); receipt `receipts/mixedfleet-urgent.json`.
- `Waremax/MixedFleetTightPeak-v1`, seeds 1000–1029 (sealed): service_level_pct 49.7 ± 8.3 (n = 30); receipt `receipts/mixedfleet-tightpeak.json`.
- `Waremax/MixedFleetTight30s-v1`, seeds 1000–1029 (sealed): service_level_pct 28.8 ± 2.2 (n = 30); receipt `receipts/mixedfleet-tight30s.json`.

## Limits

- **A strong baseline, not the best dispatcher, and no safety envelope.**
  A causal rollout beats it by +9.3 ± 2.7 points on MixedFleetTight-v1.
- The rollout's margin is +7.9 ± 2.3 on the hard scenario and not
  significant on MixedFleetTightPeak-v1 (+4.0 ± 6.1).
- Under heavy load it degrades sharply: 49.7 ± 8.3% service level on
  MixedFleetTightPeak-v1 and 28.8 ± 2.2% on MixedFleetTight30s-v1.
- It assigns work and never moves a robot; motion, congestion and collision
  handling are the simulator's. Because the simulator's controller makes the
  choice, a haud shield cannot judge it.
- Simulation only; one warehouse layout preset (`peak_hours`).
