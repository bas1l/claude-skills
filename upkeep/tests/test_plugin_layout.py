"""The upkeep folder is a Claude Code plugin whose skills are upkeep:<name>."""
import json
from pathlib import Path

UPKEEP = Path(__file__).resolve().parent.parent


def test_manifest_names_the_plugin():
    manifest = json.loads((UPKEEP / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "upkeep"


def test_each_skill_is_a_plugin_skill_with_its_own_name():
    for name in ("daily-brief", "weekly-rollup", "upkeep-review"):
        text = (UPKEEP / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        assert f"name: {name}\n" in text.replace("\r\n", "\n")
        assert not (UPKEEP.parent / name).exists(), "the old top-level skill folder is gone"
