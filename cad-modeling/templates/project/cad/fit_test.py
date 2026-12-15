"""Fit-test coupon: a short slice of any part, printed first to validate clearances before the full print.

Why a coupon: PLA clearances are starting points. A 15-20 mm slice at the TIGHTEST section prints in about 20-30 min
and tests clearance, snap force and retention with a real component in hand.

Usage:  <venv python> cad/fit_test.py PART [--z0 Z] [--height H] [--axis z] [--reference NAME] [--rotate RX RY RZ]
  PART        a name returned by assembly.assemble()
  --z0        start of the slice along the axis; omitted with --reference: the window where the reference cross-section
              is largest (tightest fit), found by sampling the reference mesh
  --height    slice height, default params.FIT_TEST_HEIGHT
Writes outputs/fit_test_<part>.{step,stl,3mf} and prints size, volume, mass and print time (ESTIMATES, not sliced).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from build123d import Box, Pos

sys.path.insert(0, str(Path(__file__).resolve().parent))
import params as P  # noqa: E402
from common import OUTPUTS, export_part, orient_for_print  # noqa: E402

AXES = {"x": 0, "y": 1, "z": 2}


def slice_part(shape, axis: str, z0: float, height: float):
    """Intersect `shape` with a slab of `height` starting at `z0` along `axis`."""
    i = AXES[axis]
    size = [1e4, 1e4, 1e4]
    size[i] = height
    centre = [0.0, 0.0, 0.0]
    centre[i] = z0 + height / 2
    return shape & (Pos(*centre) * Box(*size))


def _outline_area(section, axis_index: int) -> float:
    """Area of the largest closed outline of a Path3D section, projected along the slicing axis (shoelace; no shapely)."""
    keep = [k for k in range(3) if k != axis_index]
    best = 0.0
    for loop in section.discrete:
        xy = np.asarray(loop)[:, keep]
        x, y = xy[:, 0], xy[:, 1]
        best = max(best, abs(0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))))
    return best


def tightest_window(reference_mesh, axis: str, height: float, steps: int = 40):
    """z0 of the window whose reference cross-section area is largest (the hardest fit)."""
    i = AXES[axis]
    lo, hi = reference_mesh.bounds[0][i], reference_mesh.bounds[1][i]
    best, best_a = lo, -1.0
    normal = np.eye(3)[i]
    for z in np.linspace(lo, max(lo, hi - height), steps):
        origin = np.zeros(3)
        origin[i] = z + height / 2
        sec = reference_mesh.section(plane_origin=origin, plane_normal=normal)
        if sec is None:
            continue
        a = _outline_area(sec, i)
        if a > best_a:
            best, best_a = z, a
    return best


def estimate_time_min(volume_mm3: float, height_mm: float) -> float:
    """ESTIMATE: 0.2 mm layers, 0.4 mm nozzle, ~4.5 mm3/s average flow, 3 s per layer overhead, solid fraction applied."""
    layers = height_mm / 0.2
    return (volume_mm3 * P.SOLID_FRACTION / 4.5 + layers * 3.0) / 60.0


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser()
    ap.add_argument("part")
    ap.add_argument("--z0", type=float)
    ap.add_argument("--height", type=float, default=P.FIT_TEST_HEIGHT)
    ap.add_argument("--axis", default="z", choices=list(AXES))
    ap.add_argument("--reference")
    ap.add_argument("--rotate", type=float, nargs=3, default=(0, 0, 0), help="print rotation of the slice (deg)")
    a = ap.parse_args(argv)
    import assembly as AS
    import reference as REF
    shape = AS.assemble()[a.part]
    z0 = a.z0
    if z0 is None:
        if a.reference:
            z0 = tightest_window(REF.load_reference(a.reference), a.axis, a.height)
        else:
            z0 = shape.bounding_box().min.Z if a.axis == "z" else getattr(shape.bounding_box().min, a.axis.upper())
    sl = slice_part(shape, a.axis, z0, a.height)
    sl = orient_for_print(sl, a.rotate)
    sl.label = f"fit_test_{a.part}"
    paths = export_part(sl, f"fit_test_{a.part}", OUTPUTS)
    bb = sl.bounding_box()
    mass = sl.volume / 1000 * P.FILAMENT_DENSITY * P.SOLID_FRACTION
    t = estimate_time_min(sl.volume, bb.size.Z)
    print(f"fit test {a.part}: {a.axis} {z0:.1f}..{z0 + a.height:.1f}; print size {bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm; "
          f"volume {sl.volume:.0f} mm3; mass about {mass:.1f} g (est); print time about {t:.0f} min (estimate, not sliced)")
    print("wrote", paths["stl"])
    return dict(size=(bb.size.X, bb.size.Y, bb.size.Z), volume=sl.volume, mass_g=mass, minutes=t, z0=z0)


if __name__ == "__main__":
    main()
