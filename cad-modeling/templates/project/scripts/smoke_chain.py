"""Whole-toolchain smoke chain: build the assembly, export, check every printable part, and (if Blender is
configured and present) run the headless Blender shell and a boolean union with the first part.
Usage: <venv python> scripts/smoke_chain.py [--no-blender]        exit 0 = all pass"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cad"))
from common import OUTPUTS, PARTS_DIR, load_config  # noqa: E402

PY = sys.executable


def run(*cmd):
    print(">", " ".join(str(c) for c in cmd), flush=True)
    r = subprocess.run([str(c) for c in cmd], cwd=ROOT)
    if r.returncode:
        sys.exit(f"FAILED ({r.returncode}): {cmd[0]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-blender", action="store_true")
    a = ap.parse_args()
    OUTPUTS.mkdir(exist_ok=True)
    run(PY, "cad/assembly.py", "--no-show")
    stls = sorted(PARTS_DIR.glob("*.stl"))
    if not stls:
        sys.exit("FAILED: assembly exported no parts")
    for s in stls:
        run(PY, "scripts/check_mesh.py", s)
    for s in sorted(PARTS_DIR.glob("*.3mf"))[:1]:
        run(PY, "scripts/check_mesh.py", s)                  # also proves lxml is installed (3MF reading)
    blender = (load_config().get("tools") or {}).get("blender_exe")
    if not a.no_blender and blender and Path(blender).exists():
        run(blender, "-b", "-P", "scripts/blender_shell_smoke.py", "--", OUTPUTS / "blender_shell.stl")
        run(PY, "scripts/check_mesh.py", OUTPUTS / "blender_shell.stl")
        run(PY, "scripts/mesh_boolean.py", stls[0], OUTPUTS / "blender_shell.stl", OUTPUTS / "combo")
    else:
        print("blender step skipped (--no-blender given, or Blender not configured or not found)")
    print("SMOKE CHAIN PASSED")


if __name__ == "__main__":
    main()
