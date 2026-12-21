"""``graith new``: scaffold a skill bundle that verifies except for its evidence."""

from __future__ import annotations

from pathlib import Path

from graith import MANIFEST
from graith.bundle import open_bundle
from graith.lock import lock

MANIFEST_TEMPLATE = '''# graith/0.1 manifest. Reference: docs/spec.md in the graith repository.
graith = "0.1"
name = "{name}"
version = "0.1.0"
summary = "One sentence: what the skill does, on which target."
when_to_use = "Use when ... Do not use when ..."
licence = "MIT OR Apache-2.0"
authors = ["{author}"]
card = "CARD.md"
skill_md = "SKILL.md"

[policy]
kind = "callable"
files = ["policy/policy.py"]
entry = "policy:make_policy"
python_path = ["policy"]
options = {{}}

[target]
kind = "gymnasium"
env_ids = ["{env_id}"]

# The package that registers the environment, pinned so it installs exactly.
[[target.provider]]
package = "{package}"
version = "0.0.0"
import = "{module}"
source = "{package}==0.0.0"

# Run `graith fingerprint {env_id} --import {module}` and paste its output here.
[target.spaces]
observation = "unknown"
action = "unknown"
sha256 = "{zeros}"

[safety]
rules = ["safety/rules.lp"]
fallback = "first_safe"
require_shield = true

# Add one [[evaluation]] per receipt, then `graith eval . --write`.
# [[evaluation]]
# id = "sealed"
# env_id = "{env_id}"
# seeds = {{ first = 1000, last = 1029, split = "sealed" }}
# metrics = [{{ name = "return", source = "return" }}]
# headline = "return"
# results = "receipts/sealed.json"
# command = "graith eval . --id sealed"
# deterministic = true
# packages = {{ }}

[files]
'''

POLICY_TEMPLATE = '''"""The skill's policy. graith calls make_policy(**options) and then, per
episode, reset(env, seed) once and act(env, obs, info) every step. ``env`` is
the unwrapped environment; return an action, or None to end the episode."""


class Policy:
    def reset(self, env, seed):
        self.t = 0

    def act(self, env, obs, info):
        self.t += 1
        return 0


def make_policy():
    return Policy()
'''

RULES_TEMPLATE = """% haud rules: answer-set programming denials, ':- body.'
% No state may make a body true. Replace this example with your envelope.
:- at(robot, hazard).
"""

CARD_TEMPLATE = """# {name}

## What it does

Describe the behaviour, the target, and what the policy observes and controls.

## Limits

- State where it fails, what it was not tested on, and any held-out result.

## Provenance

Where the payload came from: repository, commit, training record.
"""


def new(folder: str | Path, name: str | None = None, env_id: str = "MyPackage/MyTask-v0",
        package: str = "my-package", module: str = "my_package",
        author: str = "your name or organisation") -> Path:
    root = Path(folder)
    if root.exists() and any(root.iterdir()):
        raise FileExistsError(f"{root} exists and is not empty")
    name = name or root.name
    (root / "policy").mkdir(parents=True)
    (root / "safety").mkdir()
    (root / "receipts").mkdir()
    (root / MANIFEST).write_text(MANIFEST_TEMPLATE.format(
        name=name, env_id=env_id, package=package, module=module, author=author, zeros="0" * 64))
    (root / "policy" / "policy.py").write_text(POLICY_TEMPLATE)
    (root / "safety" / "rules.lp").write_text(RULES_TEMPLATE)
    (root / "CARD.md").write_text(CARD_TEMPLATE.format(name=name))
    (root / "SKILL.md").write_text("")  # placeholder so lock hashes it; rewritten below
    lock(root)
    from graith.skillmd import render

    (root / "SKILL.md").write_text(render(open_bundle(root)))
    lock(root)
    return root
