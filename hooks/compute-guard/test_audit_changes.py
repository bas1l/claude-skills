"""Tests for the 2026-12-02 audit changes: viewer template allow-list, version checks, comment/string imports, denial text."""
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_compute_guard import run, verdict, world  # noqa: E402,F401

TEMPLATE = Path(__file__).resolve().parents[2] / "cad-modeling" / "templates" / "project" / "scripts" / "view_step.py"


def test_template_hash_is_registered():
    sys.path.insert(0, str(Path(__file__).parent))
    import compute_guard
    assert compute_guard.norm_hash(TEMPLATE.read_text(encoding="utf-8")) in compute_guard.VIEWER_SHA256


def test_viewer_template_allowed_by_content(world):
    dst = world["proj"] / "scripts" / "view_step.py"
    shutil.copy(TEMPLATE, dst)
    assert verdict(world, "python scripts/view_step.py outputs/remote/assembly.step") is None
    assert verdict(world, "nice python scripts/view_step.py a.step") is None
    dst.write_bytes(TEMPLATE.read_bytes().replace(b"\n", b"\r\n"))   # CRLF copy is the same content
    assert verdict(world, "python scripts/view_step.py a.step") is None


def test_renamed_build_script_is_not_allowed(world):
    build = world["proj"] / "scripts" / "view_step.py"   # named like the viewer, holds build code
    build.write_text("import trimesh\nimport build123d\nprint(build123d.Box(1, 1, 1))\n")
    assert verdict(world, "python scripts/view_step.py a.step") is not None
    other = world["proj"] / "scripts" / "innocent.py"   # template content plus one more line, under another name
    other.write_text(TEMPLATE.read_text(encoding="utf-8") + "\nbuild123d.Box(1, 1, 1)\n")
    assert verdict(world, "python scripts/innocent.py a.step") is not None
    renamed = world["proj"] / "scripts" / "show.py"   # an unmodified template under any name is the template
    shutil.copy(TEMPLATE, renamed)
    assert verdict(world, "python scripts/show.py a.step") is None


def test_assembly_stays_denied(world):
    assert verdict(world, "python cad/model.py") is not None
    (world["proj"] / "cad" / "assembly.py").write_text("from cad.model import x\nfrom ocp_vscode import show\n")
    assert verdict(world, "python cad/assembly.py") is not None
    assert verdict(world, "python cad/assembly.py --no-show") is not None


@pytest.mark.parametrize("code", [
    "import build123d; print(build123d.__version__)",
    "import trimesh, manifold3d; print(trimesh.__version__, manifold3d.__version__)",
    "import trimesh\nprint('trimesh', trimesh.__version__)",
    "from ocp_vscode import __version__; print(__version__)",
    "import OCP; print(f'{OCP.__version__}')",
])
def test_version_checks_allowed(world, code):
    q = '"%s"' % code.replace("\n", "; ").replace('"', "'") if "\n" not in code else None
    if q:
        assert verdict(world, "python -c " + q) is None, code


@pytest.mark.parametrize("code", [
    "import build123d; print(build123d.__version__); build123d.Box(1, 1, 1)",
    "import trimesh; print(trimesh.load('a.stl').volume)",
    "import build123d; x = build123d.Box(1, 1, 1)",
    "import trimesh; print(trimesh.__version__); print(trimesh.load('a.stl'))",
    "import build123d",
    "import build123d; print(1)",
])
def test_non_trivial_c_code_denied(world, code):
    r = verdict(world, 'python -c "%s"' % code)
    assert r is not None, code


def test_comment_and_string_only_imports_ignored(world):
    s = world["proj"] / "scripts"
    (s / "comment_only.py").write_text("# import trimesh\n'''\nimport build123d\n'''\nprint('from trimesh import load')\nx = 'import OCP'\n")
    assert verdict(world, "python scripts/comment_only.py") is None
    (s / "docstring_only.py").write_text('"""Uses build123d.\n\nimport trimesh\nfrom build123d import Box\n"""\nimport json\n')
    assert verdict(world, "python scripts/docstring_only.py") is None
    (s / "func_import.py").write_text("def f():\n    import trimesh\n    return trimesh\n")
    assert verdict(world, "python scripts/func_import.py") is not None
    (s / "broken.py").write_text("import trimesh\ndef (:\n")   # does not parse: regex fallback still denies
    assert verdict(world, "python scripts/broken.py") is not None
    (world["proj"] / "cad" / "quiet.py").write_text("# from build123d import Box\nVALUE = 1\n")
    (s / "uses_quiet.py").write_text("from cad.quiet import VALUE\n")
    assert verdict(world, "python scripts/uses_quiet.py") is None


def test_heredoc_bodies_of_other_commands_do_not_count(world):
    cmd = "cat > scripts/new.py <<'EOF'\nimport trimesh\nEOF\npython scripts/plain.py"
    assert verdict(world, cmd) is None
    cmd = "python - <<'EOF'\nimport trimesh\nprint(trimesh.load('a.stl'))\nEOF"
    assert verdict(world, cmd) is not None
    cmd = "python - <<'EOF'\n# import trimesh\nprint(1)\nEOF"
    assert verdict(world, cmd) is None


def test_denial_text_does_not_name_the_override(world):
    r = verdict(world, "python scripts/build.py")
    assert "COMPUTE_GUARD" not in r and "compute-guard/off" not in r and "override" not in r.lower()
    assert "Only the user can lift this guard" in r
