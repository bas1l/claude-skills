"""Numeric fit checks for the whole project (no images, no viewer). Everything is read from params.py.

  1. Part vs reference (params.FIT_PAIRS): interference volume (tolerance params.INTERFERENCE_TOL_MM3) and the gap over
     the contact region = sampled part-surface points within params.GAP_CAPTURE_MM of the reference surface.
     Gap statistics: min / max / mean / p5 / p95, fraction inside params.GAP_TARGET, count of negative gaps
     (penetration). The check fails on interference above tolerance or any gap below params.GAP_MIN_PASS.
     A pair may carry a third element {"region": (x0, x1, y0, y1, z0, z1)} to restrict the surface points.
  2. Part vs keep-out solids: hard zones must be empty, soft zones are reported only.
  3. Joint frames of the assembly coincide.
  4. Each exported printable part: fits the usable bed (offset applied), watertight, wall estimate >= MIN_WALL,
     mass estimate (ESTIMATE, +/-30 %).
Usage: <venv python> scripts/check_fit.py [--quick]      --quick skips the keep-out matrix. Exit 0 = pass, 1 = fail.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cad"))
sys.path.insert(0, str(ROOT / "scripts"))
import assembly as AS  # noqa: E402
import check_mesh as CM  # noqa: E402
import keepouts as KO  # noqa: E402
import params as P  # noqa: E402
import reference as REF  # noqa: E402
from common import fits_bed, interference_volume, load_mesh, shape_to_mesh  # noqa: E402


def signed_gap(pts: np.ndarray, ref: trimesh.Trimesh, closed: trimesh.Trimesh) -> np.ndarray:
    """Distance from points to the surface of `ref`; negative where the point is inside the closed stand-in."""
    _, d, _ = trimesh.proximity.closest_point(ref, pts)
    inside = trimesh.proximity.signed_distance(closed, pts) > 0          # trimesh: positive = inside
    return np.where(inside, -d, d)


def contact_points(part: trimesh.Trimesh, ref: trimesh.Trimesh, n: int = 4000, region=None, seed: int = 1):
    pts, _ = trimesh.sample.sample_surface(part, n, seed=seed)
    if region is not None:
        x0, x1, y0, y1, z0, z1 = region
        keep = ((pts[:, 0] >= x0) & (pts[:, 0] <= x1) & (pts[:, 1] >= y0) & (pts[:, 1] <= y1)
                & (pts[:, 2] >= z0) & (pts[:, 2] <= z1))
        pts = pts[keep]
    _, d, _ = trimesh.proximity.closest_point(ref, pts)
    return pts[d <= P.GAP_CAPTURE_MM]


def gap_stats(g: np.ndarray) -> dict:
    lo, hi = P.GAP_TARGET
    return dict(n=len(g), min=float(g.min()), max=float(g.max()), mean=float(g.mean()),
                p5=float(np.percentile(g, 5)), p95=float(np.percentile(g, 95)),
                frac_in_target=float(np.mean((g >= lo) & (g <= hi))), n_negative=int((g < 0).sum()))


def fit_checks(meshes: dict) -> list[dict]:
    rows = []
    for pair in P.FIT_PAIRS:
        part_name, ref_name = pair[0], pair[1]
        opts = pair[2] if len(pair) > 2 else {}
        part, ref, closed = meshes[part_name], REF.load_reference(ref_name), REF.closed_standin(ref_name)
        vol = interference_volume(part, closed)
        pts = contact_points(part, ref, region=opts.get("region"))
        row = dict(part=part_name, ref=ref_name, interference=vol, n_contact=len(pts))
        if len(pts):
            row.update(gap_stats(signed_gap(pts, ref, closed)))
        rows.append(row)
    return rows


def keepout_checks(meshes: dict) -> tuple[list, list]:
    hard, soft = [], []
    kos = KO.keepouts()
    for name in P.PRINT_ROTATIONS:
        for k in kos:
            v = interference_volume(meshes[name], KO.keepout_mesh(k))
            (soft if k.soft else hard).append((name, k.name, v))
    return hard, soft


def mesh_checks(paths: dict) -> list[dict]:
    rows = []
    for name, path in paths.items():
        m = load_mesh(path)
        asis, rot = fits_bed(m.extents, P.BED)
        w = CM.min_wall_thickness(m, 6000)
        mass = CM.mass_estimate_g(m.volume, P.FILAMENT_DENSITY, P.SOLID_FRACTION)
        wt = bool(m.is_watertight and m.is_winding_consistent)
        rows.append(dict(name=name, extents=tuple(m.extents), fits=rot, watertight=wt, wall=w, volume=m.volume,
                         mass_g=mass, ok=bool(rot and wt and (np.isnan(w) or w >= P.MIN_WALL))))
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="skip the keep-out matrix")
    a = ap.parse_args(argv)
    ok = True
    p = AS.assemble()
    meshes = {n: shape_to_mesh(p[n]) for n in P.PRINT_ROTATIONS}           # world pose, for interference

    print("== 1. part vs reference (gap over the contact region, positive = air) ==")
    for r in fit_checks(meshes):
        line = f"{r['part']} vs {r['ref']}: interference {r['interference']:.2f} mm3 (tol {P.INTERFERENCE_TOL_MM3})"
        if "min" in r:
            line += (f"; gap min {r['min']:.2f} max {r['max']:.2f} mean {r['mean']:.2f} p5 {r['p5']:.2f} p95 {r['p95']:.2f} mm; "
                     f"{100 * r['frac_in_target']:.0f}% within {P.GAP_TARGET}; negative {r['n_negative']}/{r['n']}")
            ok &= r["min"] >= P.GAP_MIN_PASS
        else:
            line += "; NO contact-region points (check GAP_CAPTURE_MM and the frames)"
            ok = False
        print(line)
        ok &= r["interference"] <= P.INTERFERENCE_TOL_MM3

    print("== 3. joint frames ==")
    for line in AS.joint_report(p):
        print("  ", line)
        ok &= float(line.split("offset")[1].split("mm")[0]) < 1e-6

    print("== 4. exported printable parts ==")
    paths = AS.export_all(p)
    mrows = mesh_checks(paths)
    for r in mrows:
        print(f"{r['name']:20s} bbox {r['extents'][0]:6.1f}x{r['extents'][1]:6.1f}x{r['extents'][2]:6.1f} fits-bed={r['fits']} "
              f"watertight={r['watertight']} wall~{r['wall']:.2f} vol {r['volume'] / 1000:.2f} cm3 mass~{r['mass_g']:.0f} g (est) "
              f"{'PASS' if r['ok'] else 'FAIL'}")
        ok &= r["ok"]
    print(f"mass estimate total {sum(r['mass_g'] for r in mrows):.0f} g (density {P.FILAMENT_DENSITY} x solid fraction "
          f"{P.SOLID_FRACTION}, +/-30 %)")

    if not a.quick:
        print("== 2. printable parts vs keep-out solids (assembly pose) ==")
        hard, soft = keepout_checks(meshes)
        bad = [x for x in hard if x[2] > 0.01]
        print(f"hard zones: {len(hard)} pairs tested, {len(bad)} with intersection")
        for n, k, v in bad:
            print(f"   INTERSECTS {n} / {k}: {v:.3f} mm3")
        ok &= not bad
        sbad = [x for x in soft if x[2] > 0.01]
        print(f"soft zones: {len(soft)} pairs tested, {len(sbad)} with intersection (reported only)")
        for n, k, v in sbad:
            print(f"   soft: {n} / {k}: {v:.3f} mm3")
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
