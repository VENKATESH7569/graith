"""The llm-planner kind against a fake OpenAI-compatible server (no model)."""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from graith.cli import main
from graith.lock import lock

haud = pytest.importorskip("haud")

PLAN = "move(right)\nmove(right)\nmove(right)\nmove(right)\nmove(right)\nmove(right)\n"


class FakeChat(BaseHTTPRequestHandler):
    requests: list = []

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeChat.requests.append(body)
        out = json.dumps({"choices": [{"message": {"content": PLAN}}], "usage": {}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    srv = HTTPServer(("127.0.0.1", 0), FakeChat)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/v1"
    srv.shutdown()


def test_llm_planner_behind_shield(tmp_path, server, capsys):
    from bundle_factory import make_bundle

    root = make_bundle(tmp_path / "llm", write_receipt=False, rules=False, require=True)
    (root / "policy" / "walker.py").unlink()
    (root / "policy" / "planner.toml").write_text('system = "You plan."\nuser = "{task} Write the plan."\n')
    text = (root / "graith.toml").read_text()
    policy = f'''[policy]
kind = "llm-planner"
files = ["policy/planner.toml"]
endpoint = "{server}"
model = "fake"
model_sha256 = "{"a" * 64}"
prompt = "policy/planner.toml"
task_text = "unwrapped.world.describe"
action_index = "unwrapped.world.action_index"

'''
    text = re.sub(r"\[policy\].*?\n\n(?=\[target\])", policy, text, flags=re.S)
    text = text.replace('note = "test bundle without an envelope"',
                        'instance_rules = "unwrapped.world.constraints"\nfallback = "block"')
    (root / "graith.toml").write_text(text)
    lock(root)
    capsys.readouterr()
    assert main(["run", str(root), "--seed", "0", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    # The plan walks right from 0; the step into cell 3 is blocked and skipped, so the robot
    # stops at cell 2 and the plan runs out.
    assert out["env_violations"] == 0 and out["interventions"] == 4
    assert out["ended_by"] == "policy" and out["steps"] == 2
    req = FakeChat.requests[-1]
    assert req["messages"][0]["content"] == "You plan."
    assert "Never enter cell 3" in req["messages"][1]["content"]


def test_catalogue_prompt_is_haud_verbatim():
    try:
        import tomllib
    except ModuleNotFoundError:  # pragma: no cover
        import tomli as tomllib
    from haud.llm import PLANNER_SYSTEM, SKILLS_HELP

    p = Path(__file__).resolve().parent.parent / "skills" / "haud-llm-planner-warehouse" / "prompts" / "planner.toml"
    d = tomllib.loads(p.read_text())
    assert d["system"] == PLANNER_SYSTEM
    assert d["user"] == "{task}\n\n" + SKILLS_HELP + "\n\nWrite the full plan."
