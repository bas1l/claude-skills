"""Assembly: named, coloured parts connected by build123d RigidJoints; viewer display; export for printing.

Run:  <venv python> cad/assembly.py [--no-show] [--no-export]
  --no-show    never contact the OCP viewer (use in scripts and tests)
  --no-export  skip writing outputs/parts/

How to extend: add a part module (like holder.py), build it in assemble(), give it RigidJoints at its interfaces,
connect them (connect(moving, joint, fixed, joint) moves `moving` onto `fixed`), list the printable ones in
params.PRINT_ROTATIONS. Display-only items (references, keep-outs) are never exported.
Viewer: start OCP CAD Viewer in VS Code first (see the skill's references/toolchain.md); without it the script prints
one note and still exports.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from build123d import Color, Compound, RigidJoint, Location, export_step

sys.path.insert(0, str(Path(__file__).resolve().parent))
import holder as HD  # noqa: E402
import keepouts as KO  # noqa: E402
import params as P  # noqa: E402
import reference as REF  # noqa: E402
from common import OUTPUTS, PARTS_DIR, export_part, orient_for_print  # noqa: E402

COLORS = {"holder": ("goldenrod", 1.0)}          # part name -> (colour, alpha); unknown names get grey


def _style(part, name):
    c, a = COLORS.get(name, ("lightgray", 1.0))
    part.label = name
    part.color = Color(c, a)
    return part


def assemble() -> dict:
    """All parts in the world frame, keyed by name. Keys starting with '_' are bookkeeping, not shapes."""
    p: dict = {}
    p["holder"] = _style(HD.build(), "holder")
    ref = REF.reference_shape("component")
    RigidJoint("to_holder", to_part=ref, joint_location=Location((0, 0, 0)))
    p["ref_component"] = ref

    log = []

    def connect(moving, mj, fixed, fj):
        p[fixed].joints[fj].connect_to(p[moving].joints[mj])      # build123d moves the ARGUMENT onto self
        log.append((moving, mj, fixed, fj))

    connect("ref_component", "to_holder", "holder", "ref_seat")
    p["_keepouts"] = [k for k in KO.keepouts()]
    p["_log"] = log
    return p


def joint_report(p) -> list[str]:
    out = []
    for (mv, mj, fx, fj) in p["_log"]:
        d = (p[mv].joints[mj].location.position - p[fx].joints[fj].location.position).length
        out.append(f"{mv}.{mj} -> {fx}.{fj}: frame offset {d:.2e} mm")
    return out


def printable_parts(p) -> dict:
    """Printable parts in print orientation (rotated per params.PRINT_ROTATIONS, centred, lowest point at z = 0)."""
    return {name: orient_for_print(p[name], rot) for name, rot in P.PRINT_ROTATIONS.items()}


def export_all(p) -> dict:
    """STEP + Mesher STL/3MF of every printable part into outputs/parts/, plus the whole assembly as STEP."""
    paths = {}
    for name, s in printable_parts(p).items():
        paths[name] = export_part(s, name)["stl"]
    shapes = [v for k, v in p.items() if not k.startswith("_") and k in P.PRINT_ROTATIONS]
    export_step(Compound(shapes), str(OUTPUTS / "assembly.step"))
    return paths


def show_in_viewer(p) -> bool:
    """Send everything to the OCP viewer. Never raises: with no viewer running it prints one line and returns False."""
    try:
        items = [(k, v) for k, v in p.items() if not k.startswith("_")]
        items += [(k.solid.label, k.solid) for k in p["_keepouts"]]
        names = [n for n, _ in items]
        objs = [o for _, o in items]
        rgba = [tuple(o.color) if getattr(o, "color", None) is not None else (0.5, 0.5, 0.5, 1.0) for o in objs]
        from ocp_vscode import find_and_set_port, get_port, show
        find_and_set_port()
        if get_port() is None:
            print("[viewer not running] start OCP CAD Viewer in VS Code, then run this again")
            return False
        show(*objs, names=names, colors=[c[:3] for c in rgba], alphas=[c[3] for c in rgba])
        return True
    except Exception as e:  # noqa: BLE001  (no viewer, connection refused, ...)
        print(f"[viewer not available: {type(e).__name__}: {str(e)[:100]}]")
        return False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-show", action="store_true")
    ap.add_argument("--no-export", action="store_true")
    a = ap.parse_args(argv)
    p = assemble()
    for line in joint_report(p):
        print(line)
    for k, v in p.items():
        if not k.startswith("_"):
            bb = v.bounding_box()
            print(f"{k:24s} bbox x[{bb.min.X:8.1f},{bb.max.X:8.1f}] y[{bb.min.Y:7.1f},{bb.max.Y:7.1f}] z[{bb.min.Z:7.1f},{bb.max.Z:7.1f}]")
    if not a.no_export:
        for k, v in export_all(p).items():
            print("exported", v)
    if not a.no_show:
        show_in_viewer(p)


if __name__ == "__main__":
    main()
