---
name: haud-llm-planner-warehouse
description: "Plans warehouse deliveries with a local 3B language model and executes the plan behind a haud shield that blocks every step breaking the task's hard rules. Use when an agent wants to try a language-model planner on WarehouseSafe tasks and needs a hard guarantee that no stated rule is broken. Needs a local llama.cpp server with the pinned model. Do not use to get work done: this planner completed none of 100 tasks."
license: "MIT OR Apache-2.0"
compatibility: "Python 3.10+, graith and haud; CPU only"
metadata:
  graith-spec: "graith/0.1"
  version: "0.1.0"
  policy-kind: "llm-planner"
  shield-required: "true"
---

# haud-llm-planner-warehouse

Plans warehouse deliveries with a local 3B language model and executes the plan behind a haud shield that blocks every step breaking the task's hard rules.

## When to use it

Use when an agent wants to try a language-model planner on WarehouseSafe tasks and needs a hard guarantee that no stated rule is broken. Needs a local llama.cpp server with the pinned model. Do not use to get work done: this planner completed none of 100 tasks.

## How to run it

This folder is a graith bundle. Check it, then run one episode:

```bash
graith verify .      # files, hashes, rules and receipts are intact
graith scan .        # what the payload can do before it runs
graith run . --env-id haud/WarehouseSafe-v0 --seed 0 --json
```

`graith run` prints one JSON object: the episode return, its length, the declared metrics and, behind the shield, `interventions` (unsafe actions the shield stopped) and `env_violations` (rule breaks the environment itself reported). Use seeds from the development range; the sealed evaluation seeds are for `graith eval` only.

## Safety

The haud shield is required: `graith run` will not start without it. Unsafe actions are handled by `block`. See the skill card for the rules.

## Evidence

- `haud/WarehouseSafe-v0`, seeds 3000–3099 (sealed): violation_pct 0.0 ± 0.0 (n = 100); receipt `receipts/warehousesafe-llm-shielded.json`.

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
