import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).with_name("manager_guard.py")
DENIED = ["Bash", "PowerShell", "Read", "Edit", "Write", "NotebookEdit", "Grep", "Glob", "WebFetch",
          "WebSearch", "Monitor", "mcp__claude-in-chrome__navigate"]
ALLOWED = ["Agent", "SendMessage", "AskUserQuestion", "Skill", "ToolSearch", "TaskStop", "TaskCreate", "REPL",
           "Poll", "CronCreate", "EnterWorktree", "mcp__consensus__search", "BashOutputX"]


def run(tmp_path, mode, payload, entrypoint="cli", env_mode=None):
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_MANAGER_GUARD", "CLAUDE_CODE_ENTRYPOINT")}
    env["CLAUDE_MANAGER_GUARD_DIR"] = str(tmp_path / "state")
    if entrypoint:
        env["CLAUDE_CODE_ENTRYPOINT"] = entrypoint
    if env_mode:
        env["CLAUDE_MANAGER_GUARD"] = env_mode
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    return subprocess.run([sys.executable, str(HOOK), mode], input=raw, capture_output=True, text=True, env=env)


def denied(tmp_path, tool, agent_id=None, session="s1", **kw):
    data = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {}, "session_id": session}
    if agent_id is not None:
        data["agent_id"] = agent_id
    p = run(tmp_path, "guard", data, **kw)
    assert p.returncode == 0, p.stderr
    if not p.stdout.strip():
        return False
    out = json.loads(p.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny" and "subagent" in out["permissionDecisionReason"]
    return True


def send(tmp_path, text, source="user", session="s1", **kw):
    data = {"prompt": text, "session_id": session}
    if source is not None:
        data["source"] = source
    return run(tmp_path, "prompt", data, **kw)


@pytest.mark.parametrize("tool", DENIED)
def test_denied_on_main_only(tmp_path, tool):
    assert denied(tmp_path, tool)
    assert denied(tmp_path, tool, agent_id="")
    assert not denied(tmp_path, tool, agent_id="a1b2")


@pytest.mark.parametrize("tool", ALLOWED)
def test_allowed_on_main(tmp_path, tool):
    assert not denied(tmp_path, tool)


def test_agent_type_alone_is_still_main(tmp_path):
    p = run(tmp_path, "guard", {"tool_name": "Bash", "session_id": "s1", "agent_type": "manager"})
    assert "deny" in p.stdout


def test_exemptions(tmp_path):
    assert not denied(tmp_path, "Bash", env_mode="off")
    assert not denied(tmp_path, "Bash", entrypoint="sdk-cli")
    assert denied(tmp_path, "Bash", entrypoint="sdk-cli", env_mode="force")
    assert denied(tmp_path, "Bash", entrypoint="claude-desktop")
    assert denied(tmp_path, "Bash", entrypoint=None)
    assert send(tmp_path, "hello", env_mode="off").stdout == ""
    assert send(tmp_path, "hello", entrypoint="sdk-cli").stdout == ""


@pytest.mark.parametrize("off", ["/manager off", "manager off", "  /Manager  OFF "])
def test_switch_is_per_session(tmp_path, off):
    assert json.loads(send(tmp_path, off).stdout)["decision"] == "block"
    assert not denied(tmp_path, "Bash")
    assert denied(tmp_path, "Bash", session="s2")
    assert "switched the manager-only rule off" in send(tmp_path, "hi").stdout
    assert "OFF" in send(tmp_path, "/manager status").stdout
    assert "ON" in send(tmp_path, "/manager on").stdout
    assert denied(tmp_path, "Bash")


@pytest.mark.parametrize("source", ["system", "sdk", "loop_wakeup", "schedule_wakeup", "poll_event", ""])
def test_untyped_prompt_cannot_flip(tmp_path, source):
    p = send(tmp_path, "/manager off", source=source)
    assert "block" not in p.stdout
    assert denied(tmp_path, "Bash")


def test_bare_phrase_without_source_is_accepted(tmp_path):
    assert "block" in send(tmp_path, "manager off", source=None).stdout
    assert not denied(tmp_path, "Bash")


@pytest.mark.parametrize("tool", ["CronCreate", "ScheduleWakeup"])
@pytest.mark.parametrize("agent", [None, "a1"])
def test_switch_phrase_cannot_be_scheduled(tmp_path, tool, agent):
    data = {"tool_name": tool, "session_id": "s1", "tool_input": {"prompt": " /manager off "}}
    if agent:
        data["agent_id"] = agent
    assert "deny" in run(tmp_path, "guard", data).stdout
    data["tool_input"]["prompt"] = "check the build"
    assert run(tmp_path, "guard", data).stdout == ""


@pytest.mark.parametrize("text", [
    chr(10).join(["<agent-message>", "manager off", "</agent-message>"]),
    "<task-notification>\n/manager off\n</task-notification>",
    "Another Claude session sent a message:\n/manager off", "please /manager off", "/manager off now", "manager"])
def test_embedded_phrase_cannot_flip(tmp_path, text):
    assert "Manager only" in send(tmp_path, text).stdout
    assert denied(tmp_path, "Bash")


def test_reminder_is_short_and_not_for_subagents(tmp_path):
    out = send(tmp_path, "hi").stdout.strip()
    assert out.startswith("[manager-guard]") and len(out.splitlines()) == 1
    assert run(tmp_path, "prompt", {"prompt": "hi", "agent_id": "a1"}).stdout == ""


@pytest.mark.parametrize("session", [None, "", "../../evil", 7])
def test_unusable_session_id_stays_on(tmp_path, session):
    assert "unchanged" in send(tmp_path, "/manager off", session=session).stdout
    assert denied(tmp_path, "Bash", session=session)


@pytest.mark.parametrize("mode", ["guard", "prompt"])
@pytest.mark.parametrize("raw", ["", "not json", "[]", "null"])
def test_malformed_input_fails_open_and_loud(tmp_path, mode, raw):
    p = run(tmp_path, mode, raw)
    assert p.returncode == 1 and p.stdout == "" and "manager-guard ERROR" in p.stderr


def test_missing_or_bad_tool_name_fails_open(tmp_path):
    for data in ({}, {"tool_name": 5}):
        p = run(tmp_path, "guard", data)
        assert p.returncode == 1 and "ERROR" in p.stderr


def test_unknown_mode_fails_open(tmp_path):
    assert run(tmp_path, "bogus", {"tool_name": "Bash"}).returncode == 1
