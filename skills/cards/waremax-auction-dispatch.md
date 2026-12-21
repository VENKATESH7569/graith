# waremax-auction-dispatch 0.1.0

> Assigns warehouse pickup orders to a mixed-speed robot fleet with a busy-aware auction, the strongest of waremax's built-in dispatch heuristics.

| | |
|---|---|
| Policy | `callable` |
| Target | `Waremax/MixedFleetTight-v1`, `Waremax/MixedFleetUrgent-v1`, `Waremax/MixedFleetTightPeak-v1`, `Waremax/MixedFleetTight30s-v1` |
| Safety envelope | none |
| Licence | MIT OR Apache-2.0 |
| Authors | Darg Labs contributors |
| Manifest sha256 | `e77f1544167bbbc7…` |

## What it does

Dispatches pickup orders in WareMax's mixed-fleet warehouse scenarios: 40
robots with two speeds (0.5 and 2.0 m/s), a 12-minute shift on the
`peak_hours` layout, and tight deadlines: 9 orders a minute each due one
minute after arrival (MixedFleetTight), 12 a minute (TightPeak), 30 s
deadlines (Tight30s, the hard scenario), or 30% urgent orders due in one
minute among orders due in four (Urgent). At each decision the simulator offers one task; every robot bids its
estimated time to reach it, busy robots included (time to finish the current
job, then reach the pickup). The lowest bid wins, and if that is a busy robot
the task waits for it rather than going to a worse idle one.

The dispatcher is the `auction` heuristic built into the waremax simulator.
The bundle's `policy/dispatch.py` only asks the simulator to apply it, so the
skill is pinned by the waremax-gym commit and the heuristic name.

## When to use it

Use when an agent must dispatch orders to robots in a waremax -v1 mixed-fleet scenario and needs a fast, deterministic, receipted baseline. Do not use when the best service level matters more than speed: a rollout over the simulator beats it by 4 to 9 points.

## Evidence

### `mixedfleet-tight`: Waremax/MixedFleetTight-v1, seeds 1000–1029 (sealed, waremax benchmark seeds (benchmark.py))

| metric | mean ± 95% CI | n | min | max |
|---|---|---|---|---|
| service_level_pct (headline) | 75.5 ± 3.7 | 30 | 49.1 | 92.6 |
| on_time_pct | 79.1 ± 3.5 | 30 | 55.0 | 94.4 |
| p95_lateness_s | 61.5 ± 15.6 | 30 | 8.0 | 199.7 |
| throughput_per_hour | 499.7 ± 17.0 | 30 | 410.0 | 575.0 |
| decisions | 1118 ± 130 | 30 | 596 | 2196 |
| return | 53.02 ± 7.80 | 30 | 0.70 | 91.48 |

Receipt [`receipts/mixedfleet-tight.json`](../waremax-auction-dispatch/receipts/mixedfleet-tight.json), written by `graith eval` (graith 0.1.0, Python 3.12.14, Linux x86_64).
Re-run: `graith eval skills/waremax-auction-dispatch --id mixedfleet-tight` (exact per episode).

Source claims this reproduces or compares with:

- auction in waremax's v1 benchmark: **75.5 ± 3.7** (waremax CLAIMS.md A1, A3; baselines_v1.md)
- masked-random: **42.2 ± 3.7** (waremax CLAIMS.md A1, A3)
- causal rollout (beats auction by +9.3 ± 2.7): **84.8 ± 2.4** (waremax CLAIMS.md A3)
- PPO, 50k steps, mean of 3 training seeds: **59.5 ± 3.9** (waremax CLAIMS.md A2)

### `mixedfleet-urgent`: Waremax/MixedFleetUrgent-v1, seeds 1000–1029 (sealed, waremax benchmark seeds (benchmark.py))

| metric | mean ± 95% CI | n | min | max |
|---|---|---|---|---|
| service_level_pct (headline) | 91.3 ± 2.5 | 30 | 62.2 | 98.8 |
| on_time_pct | 95.2 ± 1.4 | 30 | 81.2 | 100.0 |
| p95_lateness_s | 36.9 ± 10.6 | 30 | 0.0 | 123.1 |
| throughput_per_hour | 482.2 ± 22.5 | 30 | 345.0 | 580.0 |
| decisions | 1169 ± 272 | 30 | 665 | 4845 |
| return | 81.67 ± 5.91 | 30 | 9.84 | 101.66 |

Receipt [`receipts/mixedfleet-urgent.json`](../waremax-auction-dispatch/receipts/mixedfleet-urgent.json), written by `graith eval` (graith 0.1.0, Python 3.12.14, Linux x86_64).
Re-run: `graith eval skills/waremax-auction-dispatch --id mixedfleet-urgent` (exact per episode).

Source claims this reproduces or compares with:

- auction in waremax's v1 benchmark: **91.3 ± 2.5** (waremax CLAIMS.md A1; baselines_v1.md)
- masked-random: **81.5 ± 2.7** (waremax CLAIMS.md A1)
- causal rollout: **95.5 ± 1.4** (waremax CLAIMS.md A1)

### `mixedfleet-tightpeak`: Waremax/MixedFleetTightPeak-v1, seeds 1000–1029 (sealed, waremax benchmark seeds (benchmark.py))

| metric | mean ± 95% CI | n | min | max |
|---|---|---|---|---|
| service_level_pct (headline) | 49.7 ± 8.3 | 30 | 6.2 | 86.1 |
| on_time_pct | 59.6 ± 7.2 | 30 | 14.9 | 86.8 |
| p95_lateness_s | 125.4 ± 30.0 | 30 | 37.2 | 359.8 |
| throughput_per_hour | 534.2 ± 43.2 | 30 | 270.0 | 695.0 |
| decisions | 4529 ± 1600 | 30 | 854 | 18044 |
| return | -1.53 ± 23.25 | 30 | -153.46 | 87.05 |

Receipt [`receipts/mixedfleet-tightpeak.json`](../waremax-auction-dispatch/receipts/mixedfleet-tightpeak.json), written by `graith eval` (graith 0.1.0, Python 3.12.14, Linux x86_64).
Re-run: `graith eval skills/waremax-auction-dispatch --id mixedfleet-tightpeak` (exact per episode).

Source claims this reproduces or compares with:

- auction in waremax's v1 benchmark: **49.7 ± 8.3** (waremax CLAIMS.md A1; baselines_v1.md)
- masked-random: **18.6 ± 5.0** (waremax CLAIMS.md A1)
- causal rollout over auction, paired (not significant): **+4.0 ± 6.1** (waremax CLAIMS.md A5)

### `mixedfleet-tight30s`: Waremax/MixedFleetTight30s-v1, seeds 1000–1029 (sealed, waremax benchmark seeds (benchmark.py))

| metric | mean ± 95% CI | n | min | max |
|---|---|---|---|---|
| service_level_pct (headline) | 28.8 ± 2.2 | 30 | 18.4 | 44.8 |
| on_time_pct | 30.7 ± 2.1 | 30 | 22.0 | 45.3 |
| p95_lateness_s | 70.1 ± 13.5 | 30 | 34.0 | 204.4 |
| throughput_per_hour | 499.7 ± 17.0 | 30 | 410.0 | 575.0 |
| decisions | 1118 ± 130 | 30 | 596 | 2196 |
| return | -41.98 ± 4.99 | 30 | -62.11 | -9.55 |

Receipt [`receipts/mixedfleet-tight30s.json`](../waremax-auction-dispatch/receipts/mixedfleet-tight30s.json), written by `graith eval` (graith 0.1.0, Python 3.12.14, Linux x86_64).
Re-run: `graith eval skills/waremax-auction-dispatch --id mixedfleet-tight30s` (exact per episode).

Source claims this reproduces or compares with:

- auction in waremax's hard-band benchmark: **28.8 ± 2.2** (waremax CLAIMS.md A1, C8; baselines_v1_hard.md)
- masked-random: **10.5 ± 1.6** (waremax CLAIMS.md A1)
- causal rollout over auction, paired: **+7.9 ± 2.3** (waremax CLAIMS.md A7)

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

What `graith scan` reports about this bundle:

- **review** (code): callable policy runs Python from the bundle (policy/dispatch.py); no process, network or file-deletion calls found

## Safety envelope

None. A dispatcher assigns orders to robots; it does not move them. Paths, congestion and collisions are handled inside the waremax simulator, and the decision is made by the simulator's own controller, which a haud shield cannot see. Rules over assignments (for example, a robot barred from a zone) are a roadmap item.

## Provenance

The four scenarios, the seeds and the comparison numbers come from
[waremax](https://github.com/darg-labs/waremax) at `9a51dd2`
(`crates/waremax-gym/python/results/baselines_v1.csv` and
`baselines_v1_hard.csv`, CLAIMS rows A1–A7). `graith eval` re-ran all four
through this bundle and reproduced waremax's committed `auction` rows
episode by episode; see this repository's CLAIMS.md.

## Reproduce

```bash
pip install 'graith[run]'
pip install 'waremax-gym @ git+https://github.com/darg-labs/waremax@9a51dd29ca04d98be36640c065c7f1b0e923357b#subdirectory=crates/waremax-gym'
graith verify skills/waremax-auction-dispatch
graith eval skills/waremax-auction-dispatch
```

<details><summary>Files and hashes</summary>

| file | sha256 |
|---|---|
| `CARD.md` | `d8fadaf0b12f97ca8cb35df5034f57b5a8c1f1b4c6ef137b5c811422edda75fe` |
| `SKILL.md` | `3e0608bf1a83b4188b01f56358eceed79dc3670dd7c53f560fb31e2c86eb5018` |
| `policy/dispatch.py` | `9a226d3d28298a77fb5c4b32040b77134cb92a4ee1bdafa71a6d90463c1df705` |
| `receipts/mixedfleet-tight.json` | `10c47678d57dd81691ca52c4f9af81540de65e840a3b7ad0a81d84b7c4abbd5e` |
| `receipts/mixedfleet-tight30s.json` | `df0624aefaaf8e084db23059ce09739c567c921fbe59f788685c215ce67485a6` |
| `receipts/mixedfleet-tightpeak.json` | `60c1d2015af2989b32c97b31993a871d236f432fe4d483162978f6d61692fd43` |
| `receipts/mixedfleet-urgent.json` | `94e8ac08f4077e9b868a96c71b9a81c17621f643727cca3717abc48d4c4f9229` |

</details>
