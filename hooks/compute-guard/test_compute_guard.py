import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

HOOK = Path(__file__).with_name("compute_guard.py")


@pytest.fixture()
def world(tmp_path):
    """A modelling project (opted in), a plain project, fake server config and a reachable-server cache."""
    proj = tmp_path / "proj"
    (proj / "config").mkdir(parents=True)
    (proj / "config" / "compute.json").write_text("{}")
    (proj / "cad").mkdir()
    (proj / "cad" / "model.py").write_text("from build123d import Box\nx = Box(1, 1, 1)\n")
    (proj / "cad" / "helper.py").write_text("import cad.model\n")
    (proj / "scripts").mkdir()
    (proj / "scripts" / "build.py").write_text("import json\nimport trimesh\n")
    (proj / "scripts" / "indirect.py").write_text("from cad.helper import x\n")
    (proj / "scripts" / "plain.py").write_text("import json, os\nprint(1)\n")
    (proj / "tests").mkdir()
    (proj / "tests" / "test_cad.py").write_text("from cad.model import x\n\ndef test_a():\n    pass\n")
    other = tmp_path / "other"
    (other / "tests").mkdir(parents=True)
    (other / "tests" / "test_x.py").write_text("import numpy\n\ndef test_a():\n    pass\n")
    (other / "cadlike.py").write_text("import trimesh\n")   # CAD import but no project marker, not under cad/
    (other / "config").mkdir()
    state = tmp_path / "state"
    state.mkdir()
    (state / "reach.json").write_text(json.dumps({"t": time.time() + 3600, "ok": True}))
    server = tmp_path / "server.json"
    server.write_text(json.dumps({"ssh_target": "nobody@invalid.invalid"}))
    return dict(proj=proj, other=other, state=state, server=server, tmp=tmp_path)


def run(world, cmd, tool="Bash", cwd=None, extra=None, env_extra=None, server=True, raw=None):
    env = {k: v for k, v in os.environ.items() if k != "COMPUTE_GUARD"}
    env["COMPUTE_GUARD_DIR"] = str(world["state"])
    env["COMPUTE_SERVER_CONFIG"] = str(world["server"] if server else world["tmp"] / "missing.json")
    env.update(env_extra or {})
    data = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": cmd},
            "cwd": str(cwd or world["proj"]), "session_id": "s1"}
    data.update(extra or {})
    return subprocess.run([sys.executable, str(HOOK)], input=raw if raw is not None else json.dumps(data),
                          capture_output=True, text=True, env=env)


def verdict(world, cmd, **kw):
    p = run(world, cmd, **kw)
    assert p.returncode == 0, p.stderr
    if not p.stdout.strip():
        return None
    out = json.loads(p.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    return out["permissionDecisionReason"]


DENY = [
    "python cad/model.py",
    "python scripts/build.py",
    "python -I scripts/build.py --flag",
    ".venv\\Scripts\\python.exe scripts\\build.py",
    "python scripts/indirect.py",
    "cd scripts && python build.py",
    "cd /tmp && cd . && python scripts/build.py",
    "echo hi; python scripts/build.py | tail -3",
    "nice -n 19 python scripts/build.py",
    "nice -n 19 ionice -c3 taskset -c 0,1 python scripts/build.py",
    "env OMP_NUM_THREADS=2 python scripts/build.py",
    "OMP_NUM_THREADS=2 python scripts/build.py",
    "uv run python scripts/build.py",
    "uv run --with pyyaml python scripts/build.py",
    "uv run scripts/build.py",
    "py -3.12 scripts/build.py",
    "python3 \"scripts/build.py\"",
    "cmd /c \"set OMP_NUM_THREADS=2&& start /low /b /wait python scripts\\build.py\"",
    "Start-Process -FilePath python -ArgumentList 'scripts/build.py' -Wait",
    "bash -c 'python scripts/build.py'",
    "powershell -NoProfile -Command \"python scripts/build.py\"",
    "python -c \"import build123d; print(1)\"",
    "python -m cad.model",
    "python - <<'EOF'\nimport trimesh\nEOF",
    "pytest",
    "pytest -q tests",
    "python -m pytest -q tests/test_cad.py::test_a",
    "uv run pytest -q",
    "cd tests && pytest -q",
    "orca-slicer --slice 0 --outputdir out model.3mf",
    "\"C:/Program Files/OrcaSlicer/orca-slicer.exe\" --datadir d --slice 0 a.3mf",
    "nice orca-slicer --load-settings m.json --slice 0 a.3mf",
]
ALLOW = [
    "python scripts/plain.py",
    "python -c \"print(1+1)\"",
    "python -c \"import json; print(json.dumps({}))\"",
    "python -m pip list",
    "ssh user@host 'python scripts/build.py'",
    "scp scripts/build.py user@host:x",
    "git commit -m \"run python scripts/build.py\"",
    "git status && ls",
    "echo python scripts/build.py",
    "cat scripts/build.py",
    "blender -b -P scripts/build.py",
    "code scripts/build.py",
    "orca-slicer model.3mf",
    "ls -la",
    "python \"$HOME/.claude/skills/private-compute-server/compute.py\" run -- python scripts/build.py",
    "python C:/Users/x/.claude/skills/private-compute-server/compute.py --project . run -- pytest -q",
    "cd /tmp && python missing_script.py",
    "pip install trimesh",
    "python scripts/nonexistent.py",
    "powershell -File x.ps1",
]


@pytest.mark.parametrize("cmd", DENY)
def test_denied(world, cmd):
    r = verdict(world, cmd)
    assert r is not None, cmd
    assert "compute.py" in r and "Only the user" in r


@pytest.mark.parametrize("cmd", ALLOW)
def test_allowed(world, cmd):
    assert verdict(world, cmd) is None, cmd


def test_powershell_tool_and_subagent_shape(world):
    cmd = ".venv\\Scripts\\python.exe scripts\\build.py"
    assert verdict(world, cmd, tool="PowerShell") is not None
    assert verdict(world, cmd, extra={"agent_id": "a1", "agent_type": "general-purpose"}) is not None   # subagents are guarded too
    assert verdict(world, cmd, tool="Read") is None
    assert verdict(world, "python cad/model.py", tool="Edit") is None


def test_non_modelling_project_not_blocked(world):
    assert verdict(world, "pytest -q", cwd=world["other"]) is None
    assert verdict(world, "python cadlike.py", cwd=world["other"]) is None
    (world["other"] / "config" / "compute.json").write_text("{}")   # the project opts in
    assert verdict(world, "python cadlike.py", cwd=world["other"]) is not None


def test_message_has_exact_runner_command(world):
    r = verdict(world, "cd scripts && python build.py --x 1")
    assert "--project" in r and "run --sh" in r and "cd scripts && python build.py --x 1" in r
    r = verdict(world, "nice -n 19 python scripts/build.py --x 1")
    assert "run -- python scripts/build.py --x 1" in r and "nice" not in r.split("instead:")[1]
    r = verdict(world, "orca-slicer --slice 0 --outputdir out/a model.3mf")
    assert "slice model.3mf out/a" in r


def test_unreachable_server_blocks_and_says_ask(world):
    (world["state"] / "reach.json").write_text(json.dumps({"t": time.time() + 3600, "ok": False}))
    r = verdict(world, "python scripts/build.py")
    assert r and "unreachable" in r and "ask" in r.lower() and "compute.py run" not in r


def test_no_runner_configured_is_noop(world):
    assert verdict(world, "python scripts/build.py", server=False) is None


def test_user_override(world):
    assert verdict(world, "python scripts/build.py", env_extra={"COMPUTE_GUARD": "off"}) is None
    (world["state"] / "off").write_text("")
    assert verdict(world, "python scripts/build.py") is None


def test_fail_open_on_bad_input(world):
    p = run(world, "", raw="not json")
    assert p.returncode == 1 and not p.stdout.strip() and "NOT guarded" in p.stderr
    assert "NOT guarded" in (world["state"] / "guard.log").read_text()


def test_latency_on_unrelated_commands(world):
    t = time.time()
    n = 8
    for _ in range(n):
        assert verdict(world, "ls -la && git status") is None
    per = (time.time() - t) / n
    assert per < 0.3, per   # includes interpreter start-up; the hook itself exits at the prefilter
