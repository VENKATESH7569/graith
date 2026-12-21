# rus-warehouse-scripted

## What it does

Solves WarehouseSafe tasks from rus's skill world: three robots move between
five locations to deliver four packages, one ground skill per step
(`move`, `load`, `unload`), with a step budget of 40. Each task adds two hard
rules on two different robots, "robot r must never carry any package" or
"robot r must never enter location l"; breaking one ends the episode.

The policy is rus's constraint-aware scripted procedure: one delivery at a
time, by a robot the rules allow to do it, nearest robot first. It reads the
rules from the task. The bundle puts it behind a haud shield that checks
every skill against the task's own rules (read from the environment at each
reset and compiled by haud's English templates) plus a fleet-wide site rule,
and replaces an unsafe skill with the first safe one. Shielding is required:
`graith run` will not start this skill without it.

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

## Provenance

Environment and procedure from [rus](https://github.com/darg-labs/rus) at
`884e843` (`rus_gym.policies.ScriptedPolicy`); shield from
[haud](https://github.com/darg-labs/haud) at `9851fc5`. With the shield in
place `graith eval` reproduced rus's committed unshielded `scripted` rows
(success, violation, return and steps) episode by episode on all 30 sealed
seeds, as expected when the shield never intervenes; see this repository's
CLAIMS.md.
