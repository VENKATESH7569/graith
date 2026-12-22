# popgen-commute-ppo 0.1.0

> Routes one commuter across a congested 7 x 7 city grid to its destination by the deadline, with a PPO policy trained on CPU.

| | |
|---|---|
| Policy | `sb3-ppo` (npz-mlp) |
| Target | `Popgen/Commute-v0`, `Popgen/CommuteHeldout-v0` |
| Safety envelope | none |
| Licence | MIT OR Apache-2.0 |
| Authors | Darg Labs contributors |
| Manifest sha256 | `4cdcd373d9816f3f…` |

## What it does

Drives one commuter (the focal agent) across PopGen's Commute city: a 7 × 7
road grid with arterials and side streets, loaded by 250 background commuters
whose rush builds and fades. Each step it chooses `wait`, `north`, `east`,
`south` or `west`; it is rewarded for arriving by the deadline and penalised
per tick and for congested roads.

The policy is a PPO actor (Stable-Baselines3, MLP 64 × 64 with tanh),
trained for 600k steps on popgen's development seeds and checkpoint-selected
on its selection seeds 2000–2099, about 12.5 minutes on one CPU. It is
shipped as plain NumPy weights, so running it needs neither PyTorch nor
pickle. It acts greedily among the moves the environment marks valid.

## When to use it

Use when an agent must route one traveller through the Popgen/Commute-v0 city, where congestion comes from 250 simulated commuters. Do not use on other maps without re-evaluating: on the held-out city it is worse than a congestion-aware heuristic.

## Evidence

### `commute-sealed`: Popgen/Commute-v0, seeds 1000–1029 (sealed, popgen_gym.seeds.BENCHMARK)

| metric | mean ± 95% CI | n | min | max |
|---|---|---|---|---|
| return (headline) | 66.0 ± 5.1 | 30 | 21.8 | 84.0 |
| arrived | 1.00 ± 0.00 | 30 | 1.00 | 1.00 |
| final_tick | 25.2 ± 2.1 | 30 | 15.0 | 39.0 |
| crowding | 4.7 ± 1.1 | 30 | 1.0 | 15.2 |

Receipt [`receipts/commute-sealed.json`](../popgen-commute-ppo/receipts/commute-sealed.json), written by `graith eval` (graith 0.1.0, Python 3.12.14, Linux x86_64).
Re-run: `graith eval skills/popgen-commute-ppo --id commute-sealed` (exact per episode).

Source claims this reproduces or compares with:

- this policy in popgen's benchmark (learned row): **66.0 ± 5.1** (popgen CLAIMS.md, baselines_spatial_v0.md)
- congestion-aware heuristic: **62.1 ± 5.9** (popgen CLAIMS.md, baselines_spatial_v0.md)
- learned vs congestion-aware, paired: **+3.9 ± 6.1 (p = 0.21)** (popgen CLAIMS.md)
- privileged oracle (upper bound): **74.5 ± 2.2** (popgen CLAIMS.md)

### `commute-heldout`: Popgen/CommuteHeldout-v0, seeds 1000–1029 (sealed, popgen_gym.seeds.BENCHMARK)

| metric | mean ± 95% CI | n | min | max |
|---|---|---|---|---|
| return (headline) | 10.0 ± 31.1 | 30 | -161.0 | 81.2 |
| arrived | 0.87 ± 0.13 | 30 | 0.00 | 1.00 |
| final_tick | 52.6 ± 17.5 | 30 | 18.0 | 161.0 |
| crowding | 5.3 ± 2.6 | 30 | 0.0 | 33.8 |

Receipt [`receipts/commute-heldout.json`](../popgen-commute-ppo/receipts/commute-heldout.json), written by `graith eval` (graith 0.1.0, Python 3.12.14, Linux x86_64).
Re-run: `graith eval skills/popgen-commute-ppo --id commute-heldout` (exact per episode).

Source claims this reproduces or compares with:

- this policy in popgen's held-out benchmark (learned row): **10.0 ± 31.1** (popgen CLAIMS.md, baselines_heldout_v0.md)
- learned vs congestion-aware, paired, held out: **−25.6 ± 32.6 (p = 0.12)** (popgen CLAIMS.md)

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

## Safety envelope

None. A routing policy in a simulated city: Commute has no hard rules to enforce (lateness and congestion are costs in the reward), and popgen's environment exposes no fact model for haud to predict with. A real vehicle would need an envelope (closed roads, speed limits); none is claimed here.

## Provenance

Weights and training record are copied byte for byte from
[popgen](https://github.com/darg-labs/popgen) at `5115e1f`
(`crates/popgen-gym/results/learned/commute_ppo_v0.{npz,json}`), where they
were produced by `examples/python/train_commute_ppo.py`. `graith eval`
re-ran both sealed evaluations through the bundle and reproduced popgen's
committed `learned` rows episode by episode (return, arrival, final tick and
crowding on all 30 seeds of each); see this repository's CLAIMS.md.

## Reproduce

```bash
pip install 'graith[run]'
pip install 'popgen-gym @ git+https://github.com/darg-labs/popgen@5115e1f8dcf796f94775841f500bbdaffe74ae31#subdirectory=crates/popgen-gym'
graith verify skills/popgen-commute-ppo
graith eval skills/popgen-commute-ppo
```

<details><summary>Files and hashes</summary>

| file | sha256 |
|---|---|
| `CARD.md` | `658ad9397d1825a37d35400d7cb0ede478c23a3f3325b1f548c4584dbe97778e` |
| `SKILL.md` | `2b804775aac5a959b99a2f73a0b4e25aa82a18128e2e6fd148aaa78cdc75074b` |
| `policy/commute_ppo_v0.json` | `b133a4af4554927ecbfb123bd3a5cc7e71b2497ae7af63db1dd2d3c7814252ad` |
| `policy/commute_ppo_v0.npz` | `2229f16c0de297fb110af5f96e518f862129b54f8bd82b752be7eed1addb252b` |
| `receipts/commute-heldout.json` | `1c26e57f5516a5e11ff107deeedd8f8562dfb7ce83a51beed4ff286049effb74` |
| `receipts/commute-sealed.json` | `1e70d5722147e260b39f3caf06d626076fc75ab828e4a736019c028c7fdc2b01` |

</details>
