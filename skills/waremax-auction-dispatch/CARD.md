# waremax-auction-dispatch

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

## Provenance

The four scenarios, the seeds and the comparison numbers come from
[waremax](https://github.com/darg-labs/waremax) at `9a51dd2`
(`crates/waremax-gym/python/results/baselines_v1.csv` and
`baselines_v1_hard.csv`, CLAIMS rows A1–A7). `graith eval` re-ran all four
through this bundle and reproduced waremax's committed `auction` rows
episode by episode; see this repository's CLAIMS.md.
