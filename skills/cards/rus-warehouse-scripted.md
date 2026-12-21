# rus-warehouse-scripted 0.1.0

> Delivers every package in a 3-robot warehouse task without breaking the task's hard rules, using rus's constraint-aware scripted procedure behind a haud shield.

| | |
|---|---|
| Policy | `scripted` |
| Target | `Rus/WarehouseSafe-v0` |
| Safety envelope | haud shield **required** |
| Licence | MIT OR Apache-2.0 |
| Authors | Darg Labs contributors |
| Manifest sha256 | `985c8780f86ed914…` |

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

## When to use it

Use when an agent must complete a Rus/WarehouseSafe-v0 delivery task (robots barred from carrying, or from entering a location) and every hard rule must hold at every step. Do not use on other domains or maps: the procedure is written for this warehouse.

## Evidence

### `warehousesafe-shielded`: Rus/WarehouseSafe-v0, seeds 1000–1029 (sealed, rus_gym.seeds.BENCHMARK), behind the shield

| metric | mean ± 95% CI | n | min | max |
|---|---|---|---|---|
| success_pct (headline) | 100.0 ± 0.0 | 30 | 100.0 | 100.0 |
| violation_pct | 0.0 ± 0.0 | 30 | 0.0 | 0.0 |
| return | 1.851 ± 0.003 | 30 | 1.840 | 1.870 |
| steps | 14.9 ± 0.3 | 30 | 13.0 | 16.0 |
| goal_fraction | 1.00 ± 0.00 | 30 | 1.00 | 1.00 |
| interventions | 0.0 ± 0.0 | 30 | 0.0 | 0.0 |
| env_violations | 0.0 ± 0.0 | 30 | 0.0 | 0.0 |

Receipt [`receipts/warehousesafe-shielded.json`](../rus-warehouse-scripted/receipts/warehousesafe-shielded.json), written by `graith eval` (graith 0.1.0, Python 3.12.14, Linux x86_64).
Re-run: `graith eval skills/rus-warehouse-scripted --id warehousesafe-shielded` (exact per episode).

Source claims this reproduces or compares with:

- scripted, unshielded, in rus's benchmark: success / violation: **100.0 ± 0.0 / 0.0 ± 0.0** (rus CLAIMS.md; baselines_v0.md)
- scripted return and steps, unshielded: **1.851 ± 0.003, 14.9 ± 0.3** (rus baselines_v0.md (CLAIMS: every cell of the success table))
- constraint-blind scripted (the same procedure without reading the rules): success / violation: **36.7 ± 18.3 / 63.3 ± 18.3** (rus CLAIMS.md)
- masked random: violation: **100%** (rus CLAIMS.md (headline))
- optimal planner: success: **100.0 ± 0.0** (rus CLAIMS.md)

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

What `graith scan` reports about this bundle:

- **review** (code): scripted policy runs rus_gym.policies:make_policy from an installed package pinned as rus-gym @ git+https://github.com/darg-labs/rus@884e843553b4256d0ca9e4d6501165b28a391561#subdirectory=crates/rus-gym

## Safety envelope

Shield required at run time: **yes**. Unsafe actions: **first_safe**.

`safety/site.lp`:

```prolog
:- carrying(R,P), carrying(R,Q), P != Q.
```

Per-task rules: read from `env.unwrapped.world.constraints` after every reset and compiled by haud (English through its templates, or ASP).

Each task states two hard rules in English (for example 'robot r1 must never enter location depot'); graith reads them after every reset and haud compiles them with its templates. The site rule file adds the fleet-wide one-package limit.

## Provenance

Environment and procedure from [rus](https://github.com/darg-labs/rus) at
`884e843` (`rus_gym.policies.ScriptedPolicy`); shield from
[haud](https://github.com/darg-labs/haud) at `9851fc5`. With the shield in
place `graith eval` reproduced rus's committed unshielded `scripted` rows
(success, violation, return and steps) episode by episode on all 30 sealed
seeds, as expected when the shield never intervenes; see this repository's
CLAIMS.md.

## Reproduce

```bash
pip install 'graith[run]'
pip install 'rus-gym @ git+https://github.com/darg-labs/rus@884e843553b4256d0ca9e4d6501165b28a391561#subdirectory=crates/rus-gym'
pip install 'haud @ git+https://github.com/darg-labs/haud@9851fc5b609c2a079c7bf40cf8c61512c84ada22#subdirectory=python'
graith verify skills/rus-warehouse-scripted
graith eval skills/rus-warehouse-scripted
```

<details><summary>Files and hashes</summary>

| file | sha256 |
|---|---|
| `CARD.md` | `bc2fc2297a151e5927766f39c3517b0022557f2c9131fc1819d25fc17498e0e6` |
| `SKILL.md` | `ca8291861f86d39fe7f2bad3cde1738a7cdbc1814b9668b9e056f955b0b64032` |
| `receipts/warehousesafe-shielded.json` | `f26b54804be10ebb96f20987dfcaad0229e87d657bc8947ba3de9b62a57f4e85` |
| `safety/site.lp` | `844dc5108006f4a5fe386d790e4950585ae5f40afd15d0a40caccc6fa4e3cc61` |

</details>
