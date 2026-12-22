# popgen-commute-ppo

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

## Provenance

Weights and training record are copied byte for byte from
[popgen](https://github.com/darg-labs/popgen) at `5115e1f`
(`crates/popgen-gym/results/learned/commute_ppo_v0.{npz,json}`), where they
were produced by `examples/python/train_commute_ppo.py`. `graith eval`
re-ran both sealed evaluations through the bundle and reproduced popgen's
committed `learned` rows episode by episode (return, arrival, final tick and
crowding on all 30 seeds of each); see this repository's CLAIMS.md.
