# haud-llm-planner-warehouse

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

## Provenance

Model, server pins, prompts and per-task results from
[haud](https://github.com/darg-labs/haud) at `9851fc5`
(`receipts/llm/summary.md`, `runs.jsonl`, `calls.jsonl`, CLAIMS rows
L1–L9). The prompt file reproduces haud's `PLANNER_SYSTEM` and `SKILLS_HELP`
verbatim (checked by this repository's tests when haud is installed).
