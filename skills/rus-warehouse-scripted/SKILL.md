---
name: rus-warehouse-scripted
description: "Delivers every package in a 3-robot warehouse task without breaking the task's hard rules, using rus's constraint-aware scripted procedure behind a haud shield. Use when an agent must complete a Rus/WarehouseSafe-v0 delivery task (robots barred from carrying, or from entering a location) and every hard rule must hold at every step. Do not use on other domains or maps: the procedure is written for this warehouse."
license: "MIT OR Apache-2.0"
compatibility: "Python 3.10+, graith and rus-gym; CPU only"
metadata:
  graith-spec: "graith/0.1"
  version: "0.1.0"
  policy-kind: "scripted"
  shield-required: "true"
---

# rus-warehouse-scripted

Delivers every package in a 3-robot warehouse task without breaking the task's hard rules, using rus's constraint-aware scripted procedure behind a haud shield.

## When to use it

Use when an agent must complete a Rus/WarehouseSafe-v0 delivery task (robots barred from carrying, or from entering a location) and every hard rule must hold at every step. Do not use on other domains or maps: the procedure is written for this warehouse.

## How to run it

This folder is a graith bundle. Check it, then run one episode:

```bash
graith verify .      # files, hashes, rules and receipts are intact
graith scan .        # what the payload can do before it runs
graith run . --env-id Rus/WarehouseSafe-v0 --seed 0 --json
```

`graith run` prints one JSON object: the episode return, its length, the declared metrics and, behind the shield, `interventions` (unsafe actions the shield stopped) and `env_violations` (rule breaks the environment itself reported). Use seeds from the development range; the sealed evaluation seeds are for `graith eval` only.

## Safety

The haud shield is required: `graith run` will not start without it. Unsafe actions are handled by `first_safe`. See the skill card for the rules.

## Evidence

- `Rus/WarehouseSafe-v0`, seeds 1000–1029 (sealed): success_pct 100.0 ± 0.0 (n = 30); receipt `receipts/warehousesafe-shielded.json`.

## Limits

- **The shield never had to act here** (0 interventions on 30 sealed
  tasks); the procedure is specific to this warehouse.
- So on these seeds the shield is a guarantee, not a crutch. What it buys
  on a policy that does break rules is measured elsewhere (haud's receipts:
  an LLM planner broke a hard rule on 56 of 100 tasks unshielded and on 0
  shielded).
- The procedure is within 6% of the optimal plan length here (rus CLAIMS),
  not optimal; the BFS planner is.
- The shield is only as good as the rules and the world model: rules come
  from the task, and the prediction comes from the skill world's own exact
  model. On a robot neither would be exact.
- Symbolic skills only: no motion, perception or timing.
