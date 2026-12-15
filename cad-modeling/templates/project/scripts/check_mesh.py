"""Numeric printability check of an STL/3MF. No images: verification is numbers.

Usage: check_mesh.py model.stl [--against other.stl ...] [--min-wall MM] [--tol MM3] [--samples N]
Checks: loads, bounding box vs the usable bed (build volume minus bed offset, config/cad.yaml), bodies, watertight
and winding-consistent, volume, ray-cast minimum wall (ESTIMATE), PLA mass (ESTIMATE, +/-30 %), interference volume
against each --against mesh (manifold3d).
Exit code 0 = pass, 1 = a check failed, 2 = could not load.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cad"))
from common import fits_bed, interference_volume, load_config, load_mesh, usable_bed  # noqa: E402


def _edge_points(mesh: trimesh.Trimesh, angle_rad: float = 0.5, step: float = 0.25) -> np.ndarray:
    """Points along sharp edges (dihedral angle above angle_rad), spaced at most `step` apart."""
    sharp = mesh.face_adjacency_angles > angle_rad
    e = mesh.face_adjacency_edges[sharp]
    if len(e) == 0:
        return np.zeros((0, 3))
    a, b = mesh.vertices[e[:, 0]], mesh.vertices[e[:, 1]]
    n = np.maximum(1, np.ceil(np.linalg.norm(b - a, axis=1) / step).astype(int))
    return np.vstack([a[i] + (b[i] - a[i]) * (np.arange(k + 1)[:, None] / k) for i, k in enumerate(n)])


def min_wall_thickness(mesh: trimesh.Trimesh, n: int = 4000, seed: int = 0, edge_guard: float = 1.0) -> float:
    """Ray-cast ESTIMATE of the minimum wall: from sampled surface points shoot a ray inward and take the distance
    to the next hit; return the minimum. Samples within `edge_guard` mm of a sharp edge are skipped, because there the
    inward ray grazes the neighbouring face and returns about 0 although the wall is thick. The guard also hides a
    truly thin knife edge: check such features by section, not by this number."""
    pts, fidx = trimesh.sample.sample_surface(mesh, n, seed=seed)
    if edge_guard > 0:
        ep = _edge_points(mesh)
        if len(ep):
            from scipy.spatial import cKDTree
            keep = cKDTree(ep).query(pts)[0] > edge_guard
            pts, fidx = pts[keep], fidx[keep]
    normals = mesh.face_normals[fidx]
    eps = 1e-3
    origins = pts - normals * eps
    locs, ray_idx, _ = mesh.ray.intersects_location(origins, -normals, multiple_hits=False)
    if len(ray_idx) == 0:
        return float("nan")
    return float((np.linalg.norm(locs - origins[ray_idx], axis=1) + eps).min())


def mass_estimate_g(volume_mm3: float, density: float, solid_fraction: float) -> float:
    return volume_mm3 / 1000.0 * density * solid_fraction


def main(argv=None) -> int:
    cfg = load_config()
    chk, fil = cfg.get("check") or {}, cfg.get("filament") or {}
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("--against", nargs="*", default=[])
    p.add_argument("--min-wall", type=float, default=chk.get("min_wall_mm", 1.2))
    p.add_argument("--tol", type=float, default=5.0, help="interference below this (mm3) counts as zero")
    p.add_argument("--samples", type=int, default=4000)
    a = p.parse_args(argv)
    try:
        m = load_mesh(a.model)
    except Exception as e:  # noqa: BLE001
        print(f"LOAD FAIL: {e}")
        return 2
    ok = True
    ext = m.extents
    bed = usable_bed(cfg)
    asis, rot = fits_bed(ext, bed)
    print(f"file: {a.model}")
    if bed is None:
        print(f"bbox mm: {ext[0]:.2f} x {ext[1]:.2f} x {ext[2]:.2f}  bed check SKIPPED (no printer in config/cad.yaml)")
    else:
        print(f"bbox mm: {ext[0]:.2f} x {ext[1]:.2f} x {ext[2]:.2f}  usable bed {bed[0]:g} x {bed[1]:g} x {bed[2]:g} "
              f"(offset applied): as-is={asis} rotated={rot}")
    ok &= rot
    print(f"bodies: {len(m.split(only_watertight=False))}")
    wt = bool(m.is_watertight and m.is_winding_consistent)
    print(f"watertight: {m.is_watertight}  winding-consistent: {m.is_winding_consistent}")
    ok &= wt
    print(f"volume mm3: {m.volume:.2f}  (cm3 {m.volume / 1000:.3f})")
    ok &= m.volume > 0
    mass = mass_estimate_g(m.volume, fil.get("density_g_cm3", 1.24), fil.get("effective_solid_fraction", 0.45))
    print(f"mass estimate g: {mass:.1f}  (ESTIMATE, +/-30 %)")
    w = min_wall_thickness(m, a.samples)
    print(f"min wall estimate mm: {w:.3f}  (threshold {a.min_wall}; ray-cast ESTIMATE)")
    if not np.isnan(w):
        ok &= w >= a.min_wall
    for other in a.against:
        v = interference_volume(m, load_mesh(other))
        print(f"interference with {other}: {v:.3f} mm3 (tol {a.tol})")
        ok &= v <= a.tol
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
