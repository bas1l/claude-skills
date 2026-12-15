"""The scientific-writing folder is a Claude Code plugin: six skills, shared rules, one loop."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECTION_SKILLS = ("figures", "methods-results", "discussion-sota", "intro-conclusion", "abstract-title")
SHARED = ("references/start-here.md", "references/global.md", "references/iteration-loop.md")


def read(path):
    return Path(path).read_text(encoding="utf-8").replace("\r\n", "\n")


def frontmatter(text):
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert match, "front matter missing"
    fields = {}
    for line in match.group(1).split("\n"):
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields


def test_manifest_names_the_plugin():
    manifest = json.loads(read(ROOT / ".claude-plugin" / "plugin.json"))
    assert manifest["name"] == "scientific-writing"


def test_the_six_skills_exist_with_their_names():
    coordinator = frontmatter(read(ROOT / "SKILL.md"))
    assert coordinator["name"] == "scientific-writing"
    for name in SECTION_SKILLS:
        fields = frontmatter(read(ROOT / "skills" / name / "SKILL.md"))
        assert fields["name"] == name
        assert fields["description"]


def test_the_old_skill_folder_is_gone():
    assert not (ROOT.parent / "scientific-article-writing").exists()


def test_each_section_skill_reads_the_shared_rules_and_the_loop():
    for name in SECTION_SKILLS:
        text = read(ROOT / "skills" / name / "SKILL.md")
        for shared in SHARED:
            assert "${CLAUDE_PLUGIN_ROOT}/" + shared in text, (name, shared)
        assert "Step 1: read the shared rules" in text


def test_each_section_skill_points_multi_section_work_to_the_coordinator():
    for name in SECTION_SKILLS:
        fields = frontmatter(read(ROOT / "skills" / name / "SKILL.md"))
        assert "scientific-writing:scientific-writing" in fields["description"], name


def test_every_plugin_root_path_in_a_skill_exists():
    texts = [read(ROOT / "SKILL.md")] + [read(ROOT / "skills" / n / "SKILL.md") for n in SECTION_SKILLS]
    paths = set()
    for text in texts:
        paths.update(re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([A-Za-z0-9_./-]+?)(?=[`\s,;:)]|\.(?:\s|$))", text))
    assert paths
    for rel in sorted(paths):
        rel = rel.rstrip("/.")
        assert (ROOT / rel).exists(), rel


def test_every_references_path_in_the_guidance_exists():
    missing = []
    for md in list((ROOT / "references").rglob("*.md")) + [ROOT / "SKILL.md"]:
        for rel in re.findall(r"`((?:references|scripts)/[A-Za-z0-9_./-]+?)`", read(md)):
            rel = rel.rstrip("/.")
            if not (ROOT / rel).exists():
                missing.append((md.name, rel))
    assert not missing, missing


def test_the_parked_material_is_not_loadable():
    assert not list((ROOT / "parked").rglob("SKILL.md"))
