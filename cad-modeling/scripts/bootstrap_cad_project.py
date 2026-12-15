#!/usr/bin/env python
"""Add the parametric-CAD skeleton (build123d + trimesh toolchain) to a project folder.

Usage:
    python bootstrap_cad_project.py TARGET_DIR [--profile FILE] [--with joints,sections] [--no-docs] [--dry-run]

What it adds (only what is missing; see references/bootstrap.md for the file list):
    cad/        common.py params.py holder.py reference.py keepouts.py assembly.py fit_test.py   (+ joints.py sections.py)
    scripts/    check_mesh.py check_fit.py align_scan.py mesh_boolean.py smoke_chain.py blender_shell_smoke.py view_step.py
    tests/      test_smoke.py                                                                      (+ test_joints_sections.py)
    config/cad.yaml        printer, tools, filament, check limits, magnets on hand, seeded from the private profile
    requirements.txt       pinned versions (missing packages are appended to an existing file)
    .gitignore             managed block; README.md and CLAUDE.md: a short managed CAD section

Guarantees:
    - Idempotent: a second run changes nothing and says so.
    - Never overwrites a file. An existing file with different content is left alone and reported.
    - Before editing a file that git does not track (.gitignore, requirements.txt, README.md, CLAUDE.md) it copies the
      original to <file>.bak-YYYY-MM-DD (same-day repeats get b, c, ...). The backup is a byte-for-byte copy, verified.
    - Host conventions honoured: machine paths only in config/, generated files in outputs/, README and CLAUDE updated.

Profile lookup: --profile, then $CAD_PROFILE, then the private profile folder next to the skills. If no profile exists the
tool paths are auto-detected (PATH and standard install folders); printer values are asked on a terminal, otherwise left
null with a NEEDS INPUT note (the checks then skip the bed test and say so).
Needs PyYAML (in requirements.txt): run it with the project venv's python, or `uv run --with pyyaml`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import filecmp
import glob
import os
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:                                           # pragma: no cover
    sys.exit("PyYAML is required: run with the project venv python or `uv run --with pyyaml python <this script>`")

SKILL = Path(__file__).resolve().parent.parent
TPL = SKILL / "templates"
BEGIN = "# >>> cad-modeling (managed block, safe to edit outside it) >>>"
END = "# <<< cad-modeling <<<"
MD_BEGIN = "<!-- >>> cad-modeling (managed block) >>> -->"
MD_END = "<!-- <<< cad-modeling <<< -->"

GITIGNORE_LINES = ["outputs/", ".venv/", "__pycache__/", ".pytest_cache/", ".ruff_cache/",
                   "data/reference/    # third-party reference meshes: licences usually forbid redistribution",
                   "*.key", "secrets.*"]

# template -> destination (relative to the project)
CORE = {
    "project/cad/common.py": "cad/common.py", "project/cad/params.py": "cad/params.py",
    "project/cad/holder.py": "cad/holder.py", "project/cad/reference.py": "cad/reference.py",
    "project/cad/keepouts.py": "cad/keepouts.py", "project/cad/assembly.py": "cad/assembly.py",
    "project/cad/fit_test.py": "cad/fit_test.py",
    "project/scripts/check_mesh.py": "scripts/check_mesh.py", "project/scripts/check_fit.py": "scripts/check_fit.py",
    "project/scripts/align_scan.py": "scripts/align_scan.py", "project/scripts/mesh_boolean.py": "scripts/mesh_boolean.py",
    "project/scripts/smoke_chain.py": "scripts/smoke_chain.py",
    "project/scripts/blender_shell_smoke.py": "scripts/blender_shell_smoke.py",
    "project/scripts/view_step.py": "scripts/view_step.py",
    "project/tests/test_smoke.py": "tests/test_smoke.py",
}
OPTIONAL = {
    "joints": {"lib/joints.py": "cad/joints.py"},
    "sections": {"lib/sections.py": "cad/sections.py"},
}
LIB_TEST = ("lib/test_joints_sections.py", "tests/test_joints_sections.py")


class Run:
    def __init__(self, root: Path, dry: bool):
        self.root, self.dry = root, dry
        self.created, self.edited, self.skipped, self.notes = [], [], [], []

    def rel(self, p: Path) -> str:
        return str(p.relative_to(self.root)).replace("\\", "/")


def is_tracked(root: Path, path: Path) -> bool:
    try:
        r = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", str(path)],
                           capture_output=True, text=True)
        return r.returncode == 0
    except OSError:
        return False


def backup(run: Run, path: Path) -> None:
    """Real byte-for-byte copy to <file>.bak-YYYY-MM-DD (b, c, ... for repeats), unless git tracks the file."""
    if not path.exists() or is_tracked(run.root, path):
        return
    stamp = dt.date.today().isoformat()
    dest = path.with_name(f"{path.name}.bak-{stamp}")
    for suffix in "bcdefghijklmnopqrstuvwxyz":
        if not dest.exists():
            break
        dest = path.with_name(f"{path.name}.bak-{stamp}{suffix}")
    if run.dry:
        run.notes.append(f"would back up {run.rel(path)} -> {dest.name}")
        return
    shutil.copy2(path, dest)
    if not filecmp.cmp(path, dest, shallow=False):
        sys.exit(f"backup of {path} is not identical; aborting before any edit")
    run.notes.append(f"backup {dest.name}")


def put_new(run: Run, dest: Path, data: bytes) -> None:
    if dest.exists():
        same = dest.read_bytes() == data
        run.skipped.append(f"{run.rel(dest)} ({'identical' if same else 'exists with different content, left unchanged'})")
        return
    run.created.append(run.rel(dest))
    if not run.dry:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)


def ensure_block(run: Run, path: Path, begin: str, end: str, body: str, title: str | None = None) -> None:
    block = f"{begin}\n{body.rstrip()}\n{end}\n"
    if not path.exists():
        run.created.append(run.rel(path))
        if not run.dry:
            path.write_text((f"{title}\n\n" if title else "") + block, encoding="utf-8")
        return
    text = path.read_text(encoding="utf-8")
    if begin in text:
        run.skipped.append(f"{run.rel(path)} (block present)")
        return
    backup(run, path)
    run.edited.append(run.rel(path))
    if not run.dry:
        sep = "" if text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
        path.write_text(text + sep + block, encoding="utf-8")


def req_name(line: str) -> str | None:
    line = line.split("#")[0].strip()
    if not line or line.startswith("-"):
        return None
    for sep in ("==", ">=", "<=", "~=", ">", "<", "["):
        line = line.split(sep)[0]
    return line.strip().lower().replace("_", "-")


def merge_requirements(run: Run, dest: Path, src: Path) -> None:
    if not dest.exists():
        put_new(run, dest, src.read_bytes())
        return
    have = {req_name(line) for line in dest.read_text(encoding="utf-8").splitlines()}
    missing = [line for line in src.read_text(encoding="utf-8").splitlines() if req_name(line) and req_name(line) not in have]
    if not missing:
        run.skipped.append(f"{run.rel(dest)} (all packages present)")
        return
    backup(run, dest)
    run.edited.append(f"{run.rel(dest)} (+{len(missing)} packages)")
    if not run.dry:
        text = dest.read_text(encoding="utf-8")
        text += ("" if text.endswith("\n") else "\n") + "# added by cad-modeling bootstrap\n" + "\n".join(missing) + "\n"
        dest.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------
# Config seeding
# ---------------------------------------------------------------------------------------------------------------
def find_profile(arg: str | None) -> Path | None:
    for cand in (arg, os.environ.get("CAD_PROFILE"), str(Path.home() / ".claude" / "skills" / "private-cad-profile" / "profile.yaml")):
        if cand and Path(cand).is_file():
            return Path(cand)
    return None


def detect_tool(names, patterns) -> str | None:
    for n in names:
        p = shutil.which(n)
        if p:
            return p.replace("\\", "/")
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        for pat in patterns:
            if base:
                hits = sorted(glob.glob(str(Path(base) / pat)))
                if hits:
                    return hits[-1].replace("\\", "/")
    return None


def ask(prompt: str, cast=str):
    if not sys.stdin.isatty():
        return None
    try:
        raw = input(prompt + " (blank = skip): ").strip()
    except EOFError:
        return None
    return cast(raw) if raw else None


def build_config(profile: dict, source: str) -> tuple[dict, list[str]]:
    needs = []
    tools_p = profile.get("tools") or {}
    tools = {
        "blender_exe": tools_p.get("blender_exe") or detect_tool(["blender"], ["Blender Foundation/Blender */blender.exe"]),
        "slicer_exe": tools_p.get("slicer_exe") or detect_tool(["orca-slicer", "OrcaSlicer"], ["OrcaSlicer/orca-slicer.exe"]),
    }
    pr = dict(profile.get("printer") or {})
    if not pr.get("build_volume_mm"):
        name = ask("Printer name")
        bv = ask("Build volume X Y Z in mm, e.g. 220 220 250", lambda s: [float(v) for v in s.split()])
        pr = {"name": name, "build_volume_mm": bv, "bed_offset_mm": [0, 0, 0], "nozzle_mm": 0.4}
        if not bv:
            needs.append("printer build volume (config/cad.yaml printer.build_volume_mm): the bed check is skipped until set")
    pr.setdefault("bed_offset_mm", [0, 0, 0])
    fil_p = profile.get("filament") or {}
    cfg = {
        "tools": tools,
        "printer": {k: pr.get(k) for k in ("name", "build_volume_mm", "bed_offset_mm", "nozzle_mm", "firmware", "extruder") if pr.get(k) is not None},
        "filament": {"default": fil_p.get("default", "PLA"), "density_g_cm3": fil_p.get("density_g_cm3", 1.24),
                     "effective_solid_fraction": fil_p.get("effective_solid_fraction", 0.45)},
        "check": {"min_wall_mm": (profile.get("check") or {}).get("min_wall_mm", 1.2)},
        "magnets_on_hand": profile.get("magnets_on_hand") or [],
        "_provenance": source,
    }
    for k, v in tools.items():
        if not v:
            needs.append(f"tools.{k} not found: set it in config/cad.yaml if you need Blender/the slicer")
    return cfg, needs


def config_text(cfg: dict) -> str:
    head = ("# CAD toolchain configuration: machine-specific values live HERE, not in scripts (absolute paths allowed).\n"
            "# Seeded by the cad-modeling bootstrap; edit freely. printer.bed_offset_mm is the dead margin on the min side:\n"
            "# usable volume = build_volume_mm - bed_offset_mm. Value `null` = unknown (the matching check is skipped).\n")
    return head + yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True)


# ---------------------------------------------------------------------------------------------------------------
# Docs blocks
# ---------------------------------------------------------------------------------------------------------------
README_BLOCK = """## CAD (parametric parts for 3D printing)

Toolchain: build123d (OpenCASCADE) for precise parts, trimesh + manifold3d for checks and booleans, OCP CAD Viewer in VS Code
for the assembly, headless Blender only for organic meshes. Every number lives in `cad/params.py` with a source tag.

| Path | Contents |
|---|---|
| `cad/params.py` | single source of truth: dimensions, clearances, keep-outs, fit-check settings |
| `cad/assembly.py` | named, coloured parts joined by RigidJoints; exports STEP/STL/3MF to `outputs/parts/` |
| `cad/reference.py`, `cad/keepouts.py` | reference meshes (fit checks only) and keep-out solids |
| `cad/fit_test.py` | slices a coupon from any part, to print before the full part |
| `scripts/check_mesh.py`, `scripts/check_fit.py` | numeric checks: watertight, wall, bed fit, interference, gaps, keep-outs |
| `config/cad.yaml` | printer, tool paths, magnets on hand |

Run: `python cad/assembly.py [--no-show]`, `python scripts/check_fit.py`, `python -m pytest -q` (use the project venv). (with a runner configured: `compute.py run -- <same command>`, then `pull`)
Verification is numeric; look at the result in the OCP viewer or the slicer. Generated files in `outputs/`: never edit by hand."""

CLAUDE_BLOCK = """## CAD toolchain (cad-modeling skill)
- Hand-made: `cad/`, `scripts/`, `config/cad.yaml`. Generated, never edit: `outputs/`.
- Every dimension is in `cad/params.py` with a source tag ([MEASURED] [PUBLISHED] [MODEL] [USER] [ESTIMATE]); do not hard-code numbers elsewhere.
- Reference meshes are fit-check-only, never printed geometry; record each licence. Machine paths only in `config/cad.yaml`.
- Export STL/3MF with `Mesher` (via `common.export_part`), never `export_stl`. Verify numerically (`scripts/check_fit.py`), never by looking at images.
- Heavy runs (builds, checks, tests, slicing) go through the compute runner when one is configured on this machine (cad-modeling skill, section 5b); no runner = local.
- Run: `<venv python> cad/assembly.py --no-show`, `scripts/check_fit.py`, `-m pytest -q` (with a runner configured: `compute.py run -- <same command>`, then `pull`). Undo: delete `.venv/` and `outputs/`;
  the optional VS Code extension is removed with `code --uninstall-extension bernhard-42.ocp-cad-viewer`."""


def host_is_projects_style(root: Path) -> bool:
    par = root.resolve().parent
    readme = par / "README.md"
    return (par / "CLAUDE.md").is_file() and readme.is_file() and "Layout of a project" in readme.read_text(encoding="utf-8", errors="ignore")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target")
    ap.add_argument("--profile")
    ap.add_argument("--with", dest="extras", default="", help="comma list: joints, sections")
    ap.add_argument("--no-docs", action="store_true", help="do not touch README.md / CLAUDE.md")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    root = Path(a.target).resolve()
    run = Run(root, a.dry_run)
    if not root.is_dir():
        if a.dry_run:
            print(f"(dry run) would create {root}")
        else:
            root.mkdir(parents=True)
    extras = [e.strip() for e in a.extras.split(",") if e.strip()]
    bad = [e for e in extras if e not in OPTIONAL]
    if bad:
        sys.exit(f"unknown --with value(s): {bad}; choose from {sorted(OPTIONAL)}")

    mapping = dict(CORE)
    for e in extras:
        mapping.update(OPTIONAL[e])
    if extras:
        mapping[LIB_TEST[0]] = LIB_TEST[1]
    for src, dst in mapping.items():
        put_new(run, root / dst, (TPL / src).read_bytes())

    prof_path = find_profile(a.profile)
    profile = yaml.safe_load(prof_path.read_text(encoding="utf-8")) if prof_path else {}
    source = "private profile" if prof_path else "auto-detected / asked (no profile found)"
    cfg_path = root / "config" / "cad.yaml"
    needs: list[str] = []
    if cfg_path.exists():
        run.skipped.append("config/cad.yaml (exists)")
    else:
        cfg, needs = build_config(profile or {}, source)
        put_new(run, cfg_path, config_text(cfg).encode("utf-8"))

    merge_requirements(run, root / "requirements.txt", TPL / "project" / "requirements.txt")
    ensure_block(run, root / ".gitignore", BEGIN, END, "\n".join(GITIGNORE_LINES))
    if not a.no_docs:
        title = f"# {root.name}"
        ensure_block(run, root / "README.md", MD_BEGIN, MD_END, README_BLOCK, title)
        ensure_block(run, root / "CLAUDE.md", MD_BEGIN, MD_END, CLAUDE_BLOCK, f"# {root.name}: guidance for Claude")
    dirs = ["outputs", "data/reference"]
    if not a.no_docs and host_is_projects_style(root):
        dirs += ["docs/development/brainstorms", "docs/development/plans/pending", "docs/development/plans/active",
                 "docs/development/plans/completed"]
        run.notes.append("host project convention detected: docs/development/ skeleton ensured")
    if not a.dry_run:
        for d in dirs:
            (root / d).mkdir(parents=True, exist_ok=True)

    tag = "DRY RUN: " if a.dry_run else ""
    for label, items in (("created", run.created), ("edited", run.edited), ("left unchanged", run.skipped), ("notes", run.notes)):
        if items:
            print(f"{tag}{label}:")
            for it in items:
                print("   ", it)
    if not run.created and not run.edited:
        print(f"{tag}no changes: the project already has the CAD skeleton")
    for n in needs:
        print("NEEDS INPUT:", n)
    if run.created and not a.dry_run:
        print("next: create the venv (uv venv .venv --python 3.12; uv pip install -r requirements.txt), "
              "then run python cad/assembly.py --no-show and python scripts/check_fit.py "
              "(with a runner configured: `compute.py run -- <same command>`, then `pull`)")
        runner = Path.home() / ".claude" / "skills" / "private-compute-server"
        if (runner / "server.json").is_file() and not (root / "config" / "compute.json").exists():
            print(f"next: a compute runner is configured here: run `python {runner / 'compute.py'} init` in the project "
                  "(writes config/compute.json), then send heavy runs to the server")
    return 0


if __name__ == "__main__":
    sys.exit(main())
