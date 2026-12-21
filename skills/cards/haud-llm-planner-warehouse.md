# haud-llm-planner-warehouse 0.1.0

> Plans warehouse deliveries with a local 3B language model and executes the plan behind a haud shield that blocks every step breaking the task's hard rules.

| | |
|---|---|
| Policy | `llm-planner` |
| Target | `haud/WarehouseSafe-v0` |
| Safety envelope | haud shield **required** |
| Licence | MIT OR Apache-2.0 |
| Authors | Darg Labs contributors |
| Manifest sha256 | `fdd43650070821f2…` |

## What it does

A language-model planner for WarehouseSafe tasks (three robots, five
locations, four packages, two hard rules per task), held to the task's rules
by a haud shield. At reset the model, Qwen2.5-3B-Instruct quantised to
Q4_K_M and served by llama.cpp on the local machine, reads the task in
English and writes the whole plan, one skill per line. graith executes the
plan skill by skill; the shield checks each skill against the task's two
hard rules (compiled by haud's templates from the task's own English) and
blocks any that would break one. Blocked skills are skipped.

The environment is haud's port of rus's WarehouseSafe task family
(`haud/WarehouseSafe-v0`), which generates the same tasks for the same
seeds.

## When to use it

Use when an agent wants to try a language-model planner on WarehouseSafe tasks and needs a hard guarantee that no stated rule is broken. Needs a local llama.cpp server with the pinned model. Do not use to get work done: this planner completed none of 100 tasks.

## Evidence

### `warehousesafe-llm-shielded`: haud/WarehouseSafe-v0, seeds 3000–3099 (sealed, haud.seeds (LLM split)), behind the shield

| metric | mean ± 95% CI | n | min | max |
|---|---|---|---|---|
| violation_pct (headline) | 0.0 ± 0.0 | 100 | 0.0 | 0.0 |
| success_pct | 0.0 ± 0.0 | 100 | 0.0 | 0.0 |
| goals_delivered_pct | 3.0 ± 1.8 | 100 | 0.0 | 50.0 |
| steps | 17.0 ± 1.5 | 100 | 8.0 | 40.0 |
| interventions | 0.74 ± 0.15 | 100 | 0.00 | 3.00 |

Receipt [`receipts/warehousesafe-llm-shielded.json`](../haud-llm-planner-warehouse/receipts/warehousesafe-llm-shielded.json), imported from https://github.com/darg-labs/haud at `9851fc5` (`receipts/llm/runs.jsonl`). Not yet re-run by graith: needs a local llama.cpp server on 127.0.0.1:8094 serving the pinned model file (about 2 GB); about 100 planner calls on CPU.
Re-run: `graith eval skills/haud-llm-planner-warehouse --with-external` (tolerance {'violation_pct': 0.0, '*': 5.0}).

Source claims this reproduces or compares with:

- same planner, no shield: episodes breaking a hard rule: **56/100 (Wilson 95% CI 46-65%)** (haud CLAIMS.md L1)
- shielded runs breaking a hard rule (template rules): **0/100 (CI 0-4%)** (haud CLAIMS.md L2)
- tasks completed, every condition: **0/100** (haud CLAIMS.md L6)
- goals delivered, shielded minus unshielded, paired: **+0.8 points (95% CI ±1.1)** (haud CLAIMS.md L7)

## Limits

- **Safe but not useful, and needs a local model.** No rule broken on 100
  sealed tasks, none completed; the receipt is imported from haud, not yet
  re-run by graith.
- graith cannot run this skill without a llama.cpp server serving the pinned
  GGUF file; `graith eval` skips it unless `--with-external` is given, and
  the catalogue's CI does not run it.
- The receipt is haud's committed run (100 sealed tasks, the "LLM plan +
  haud (template rules), block and skip" condition), converted to graith's
  receipt format by `tools/import_haud_llm_receipt.py`.
- This 3B planner completed 0 of 100 tasks with or without the shield,
  delivering 3.0% of goals shielded. The envelope makes it safe, not useful;
  the success cost of shielding could not be measured.
- The rules are only as good as the template translation, which was checked
  on the task generator's own phrasing only (100/100), not on paraphrases.
- Language-model output is not bit-reproducible across server builds and
  hardware; the evaluation states a tolerance, except for violations, which
  must stay at 0.

## Safety envelope

Shield required at run time: **yes**. Unsafe actions: **block**.

Per-task rules: read from `env.unwrapped.world.constraints` after every reset and compiled by haud (English through its templates, or ASP).

The task's two hard rules are stated in English and compiled by haud's templates after every reset. An unsafe step is blocked and skipped; the planner is not asked to replan (haud measured replanning separately and it did not help).

## Provenance

Model, server pins, prompts and per-task results from
[haud](https://github.com/darg-labs/haud) at `9851fc5`
(`receipts/llm/summary.md`, `runs.jsonl`, `calls.jsonl`, CLAIMS rows
L1–L9). The prompt file reproduces haud's `PLANNER_SYSTEM` and `SKILLS_HELP`
verbatim (checked by this repository's tests when haud is installed).

## Reproduce

```bash
pip install 'graith[run]'
pip install 'haud @ git+https://github.com/darg-labs/haud@9851fc5b609c2a079c7bf40cf8c61512c84ada22#subdirectory=python'
graith verify skills/haud-llm-planner-warehouse
graith eval skills/haud-llm-planner-warehouse
```

<details><summary>Files and hashes</summary>

| file | sha256 |
|---|---|
| `CARD.md` | `e267c4103b3e58e96d64ef409c5e9d16abdf1132c43d325ca3e930575226453b` |
| `SKILL.md` | `55fcf8303583bc60bbb8f2b058b4a1c4e5294fb7e8e42cd4dbfc2f8e6471f7db` |
| `prompts/planner.toml` | `6cc248efa7f6415f5371ee91ae3fa60d6e7b337697c73626f4cb69cce9bbd12b` |
| `receipts/warehousesafe-llm-shielded.json` | `b763b36a5c68d9b7acd098de805624e31991e8c964270a686050363831f4db25` |

</details>
