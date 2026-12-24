"""Builds small but complete bundles for the tests."""

from __future__ import annotations

from pathlib import Path

from graith.bundle import open_bundle
from graith.cli import main
from graith.envs import fingerprint
from graith.lock import lock
from graith.skillmd import render as render_skill_md

POLICY = '''
class Walker:
    """Always step right."""

    def reset(self, env, seed):
        pass

    def act(self, env, obs, info):
        return 1


def make_policy(direction="right"):
    return Walker()
'''

CARD = """# line-walker

## What it does

Walks right along a line until it reaches the goal cell.

## Limits

- It walks straight through the hazard unless the shield stops it.
"""


def manifest(env_id="GraithTest/Line-v0", spaces_sha="0" * 64, shielded=False, deterministic=True,
             tolerance=None, rules=True, require=False, shield_report=False):
    tol = f"tolerance = {tolerance}\n" if tolerance is not None else ""
    report = 'shield_report = "receipts/line.haud.json"\n' if shield_report else ""
    safety = ('rules = ["safety/rules.lp"]\nfallback = "first_safe"\n' if rules else
              'note = "test bundle without an envelope"\n')
    return f'''graith = "0.1"
name = "line-walker"
version = "0.1.0"
summary = "Walks a robot right along a line to the goal cell."
when_to_use = "Use when a robot must reach the end of the test line. Do not use outside tests."
licence = "MIT OR Apache-2.0"
authors = ["Darg Labs contributors"]
card = "CARD.md"
skill_md = "SKILL.md"

[policy]
kind = "callable"
files = ["policy/walker.py"]
entry = "walker:make_policy"
python_path = ["policy"]
options = {{ direction = "right" }}

[target]
kind = "gymnasium"
env_ids = ["GraithTest/Line-v0", "GraithTest/NoisyLine-v0"]

[[target.provider]]
package = "graith-testenv"
version = "0.0.0"
import = "graith_testenv"
source = "graith-testenv==0.0.0"

[target.spaces]
observation = "Box"
action = "Discrete(3)"
sha256 = "{spaces_sha}"

[safety]
{safety}require_shield = {str(require).lower()}

[[evaluation]]
id = "line"
env_id = "{env_id}"
seeds = {{ first = 100, last = 109, split = "sealed" }}
metrics = [
  {{ name = "return", source = "return", digits = 2 }},
  {{ name = "steps", source = "steps" }},
  {{ name = "violation", source = "info_any.violation" }},
  {{ name = "final_pos", source = "info.pos" }},
]
headline = "return"
results = "receipts/line.json"
{report}command = "graith eval . --id line"
deterministic = {str(deterministic).lower()}
shielded = {str(shielded).lower()}
{tol}packages = {{ gymnasium = "1" }}

[files]
'''


def make_bundle(root: Path, write_receipt=True, **kw) -> Path:
    import graith_testenv  # noqa: F401
    import gymnasium as gym

    root = Path(root)
    (root / "policy").mkdir(parents=True)
    (root / "safety").mkdir()
    (root / "policy" / "walker.py").write_text(POLICY)
    (root / "safety" / "rules.lp").write_text("% the hazard cell\n:- at(3).\n")
    (root / "CARD.md").write_text(CARD)
    (root / "SKILL.md").write_text("")
    sha = fingerprint(gym.make("GraithTest/Line-v0"))["sha256"]
    (root / "graith.toml").write_text(manifest(spaces_sha=sha, **kw))
    if not kw.get("rules", True):
        (root / "safety" / "rules.lp").unlink()
        (root / "safety").rmdir()
    lock(root)
    (root / "SKILL.md").write_text(render_skill_md(open_bundle(root)))
    lock(root)
    if write_receipt:
        assert main(["eval", str(root), "--write"]) == 0
    (root / "SKILL.md").write_text(render_skill_md(open_bundle(root)))
    lock(root)
    return root
