# Roadmap

Every line is an open issue; nothing goes here without one. Fields, priorities
and the other Darg Labs projects are on the
[Darg Labs roadmap board](https://github.com/orgs/darg-labs/projects/1).

## Now

- Re-run the LLM-planner receipt with `graith eval` on a local llama.cpp server, replacing the imported one if it reproduces ([#1](https://github.com/darg-labs/graith/issues/1)).
- Check that every number on a skill card comes from a receipt or a cited reference ([#6](https://github.com/darg-labs/graith/issues/6)).
- Add a bundle where the shield has to act: rus's constraint-blind procedure behind haud ([#7](https://github.com/darg-labs/graith/issues/7)).
- Package rus's optimal planner on WarehouseSafe and the hard band ([#9](https://github.com/darg-labs/graith/issues/9)).
- Write a tutorial for packaging a first skill ([#13](https://github.com/darg-labs/graith/issues/13)).
- Fingerprint more Gymnasium space types ([#15](https://github.com/darg-labs/graith/issues/15)).
- Add help text to every argument of every subcommand ([#17](https://github.com/darg-labs/graith/issues/17)).
- Print `graith eval` results as JSON for CI and agents ([#19](https://github.com/darg-labs/graith/issues/19)).
- Unit-test the npz-mlp policy loader, its activations and its action masks ([#20](https://github.com/darg-labs/graith/issues/20)).
- Test the `info_sum`, `info_max` and ratio metric sources, and `graith deps` ([#21](https://github.com/darg-labs/graith/issues/21)).
- Record the real CPU model and NumPy's BLAS in every new receipt ([#22](https://github.com/darg-labs/graith/issues/22)).
- Refuse `eval --write --limit` before any episode runs ([#23](https://github.com/darg-labs/graith/issues/23)).
- Add a CartPole example bundle with an npz-mlp payload that needs no Rust toolchain ([#24](https://github.com/darg-labs/graith/issues/24)).
- Write a tutorial on using bundles as Agent Skills from Claude Code and Codex ([#25](https://github.com/darg-labs/graith/issues/25)).

## Next

- Design keyless signing with a transparency log alongside the Ed25519 signatures, and sign the catalogue ([#2](https://github.com/darg-labs/graith/issues/2)).
- Run a LeRobot policy as a bundle in simulation ([#3](https://github.com/darg-labs/graith/issues/3)).
- Convert Stable-Baselines3 PPO zips to the pickle-free `npz-mlp` payload ([#11](https://github.com/darg-labs/graith/issues/11)).
- Build and smoke-test a wheel in CI, without publishing ([#12](https://github.com/darg-labs/graith/issues/12)).
- Extend `graith scan` to the provider packages a bundle imports ([#14](https://github.com/darg-labs/graith/issues/14)).
- Document and template a separate check-before-merge registry repository ([#16](https://github.com/darg-labs/graith/issues/16)).
- Generate shell completions for bash, zsh and fish ([#18](https://github.com/darg-labs/graith/issues/18)).
- Document the JSON outputs of verify, scan, run and `index.json` ([#26](https://github.com/darg-labs/graith/issues/26)).
- Let policies return continuous (Box) actions ([#27](https://github.com/darg-labs/graith/issues/27)).
- Express Gaussian actors for continuous control in npz-mlp ([#28](https://github.com/darg-labs/graith/issues/28)).
- Record the datasets a policy was trained on, with revisions and licences ([#30](https://github.com/darg-labs/graith/issues/30)).
- Measure whether the catalogue receipts reproduce across OSes and CPU architectures ([#33](https://github.com/darg-labs/graith/issues/33)).
- Measure the shield's cost per decision ([#35](https://github.com/darg-labs/graith/issues/35)).
- Measure what `graith scan` catches, on a planted-bundle corpus with a sealed half ([#36](https://github.com/darg-labs/graith/issues/36)).
- Carry a haud run report with each shielded evaluation, and have `graith verify` check it and `graith eval` regenerate it ([#41](https://github.com/darg-labs/graith/issues/41)).

## Later

- Specify and exercise a ROS 2 robot-profile target ([#4](https://github.com/darg-labs/graith/issues/4)).
- Mirror catalogue bundles to the Hugging Face Hub ([#5](https://github.com/darg-labs/graith/issues/5)).
- Package waremax's causal rollout dispatcher ([#8](https://github.com/darg-labs/graith/issues/8)).
- Research a haud envelope for dispatch decisions ([#10](https://github.com/darg-labs/graith/issues/10)).
- Package a published MuJoCo locomotion policy, with tolerances set across machines ([#29](https://github.com/darg-labs/graith/issues/29)).
- Evaluate on vectorised and GPU simulators, starting with Gymnasium vector environments ([#31](https://github.com/darg-labs/graith/issues/31)).
- Package a second LeRobot policy: ACT on a gym-aloha task ([#32](https://github.com/darg-labs/graith/issues/32)).
- Research an equivalence test to replace the absolute tolerance for stochastic evaluations ([#34](https://github.com/darg-labs/graith/issues/34)).
