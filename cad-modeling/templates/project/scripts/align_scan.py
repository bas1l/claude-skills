"""Align a scan (or any mesh in an unknown frame) to a reference model by multi-start trimmed ICP, and report how far
the answer can be trusted.

Usage: align_scan.py --moving scan.stl --target model.stl --out alignment.json [--no-mirror] [--trim 0.6]
                     [--samples-moving 15000] [--samples-target 60000] [--max-rms 0.5] [--min-ratio 2.0]
Starts: PCA axes with every proper sign combination, with and without mirroring the moving mesh in x (a downloaded
"right" model is often left-handed). Each start runs trimmed ICP (keeps the best `trim` fraction of closest pairs, so
parts only one mesh has, such as buttons, do not pull the fit).

RELIABILITY SIGNALS (both are printed and stored):
  rms            trimmed rms of the best start. Low (about 0.5 mm or less for these meshes) = the surfaces agree.
  ratio          second-best start's rms divided by the best. Close to 1 = another pose fits almost as well, the
                 answer is ambiguous (a symmetric shape, a handle with no features).
Trust the transform only if rms <= --max-rms AND ratio >= --min-ratio. Otherwise fall back to section measurements
(slice both meshes at known heights and compare the outlines). The verdict is stored as "reliable".
The JSON holds a rigid transform and statistics only, no mesh geometry; reference.py reads it ("align_json").
"""
import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree


def pca(pts):
    c = pts.mean(0)
    return c, np.linalg.svd(pts - c, full_matrices=False)[2]


def icp(pts, R, t, tree, ref, iters=60, trim=0.6):
    for _ in range(iters):
        q = pts @ R.T + t
        d, i = tree.query(q)
        k = d <= np.quantile(d, trim)
        a, b = q[k], ref[i[k]]
        ca, cb = a.mean(0), b.mean(0)
        u, _, vt = np.linalg.svd((a - ca).T @ (b - cb))
        dR = vt.T @ np.diag([1, 1, np.sign(np.linalg.det(vt.T @ u.T))]) @ u.T
        R, t = dR @ R, dR @ t + (cb - dR @ ca)
    d, _ = tree.query(pts @ R.T + t)
    core = np.sort(d)[: int(trim * len(d))]
    return R, t, float(np.sqrt(np.mean(core ** 2))), float(np.median(d)), float(np.quantile(d, 0.9))


def align(moving: trimesh.Trimesh, target: trimesh.Trimesh, mirror=(False, True), trim=0.6, n_move=15000, n_target=60000,
          max_rms=0.5, min_ratio=2.0, seed=0, verbose=True) -> dict:
    np.random.seed(seed)
    tp, mp = target.sample(n_target), moving.sample(n_move)
    tree = cKDTree(tp)
    ct, vt = pca(tp)
    runs = []
    for mir in mirror:
        pts = mp * np.array([-1, 1, 1]) if mir else mp
        cp, vp = pca(pts)
        for signs in itertools.product([1, -1], repeat=3):
            r0 = vt.T @ np.diag(signs) @ vp
            if np.linalg.det(r0) < 0:
                continue
            R, t, rms, med, p90 = icp(pts, r0, ct - r0 @ cp, tree, tp, trim=trim)
            runs.append(dict(mirror=mir, signs=signs, rms=rms, median=med, p90=p90, R=R, t=t))
            if verbose:
                print(f"mirror={mir} signs={signs} rms {rms:.3f} median {med:.3f} p90 {p90:.3f}", flush=True)
    runs.sort(key=lambda r: r["rms"])
    best, second = runs[0], (runs[1] if len(runs) > 1 else runs[0])
    ratio = second["rms"] / best["rms"] if best["rms"] > 0 else float("inf")
    return dict(mirror_scan_x=best["mirror"], R=best["R"].tolist(), t=best["t"].tolist(),
                trimmed_rms_mm=best["rms"], median_mm=best["median"], p90_mm=best["p90"],
                second_best_rms_mm=second["rms"], loss_ratio_second_over_best=ratio,
                reliable=bool(best["rms"] <= max_rms and ratio >= min_ratio),
                thresholds=dict(max_rms=max_rms, min_ratio=min_ratio, trim=trim),
                note="trimmed ICP; p90 is high when the moving mesh has features the target lacks")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--moving", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-mirror", action="store_true", help="do not try the mirrored moving mesh")
    ap.add_argument("--trim", type=float, default=0.6)
    ap.add_argument("--samples-moving", type=int, default=15000)
    ap.add_argument("--samples-target", type=int, default=60000)
    ap.add_argument("--max-rms", type=float, default=0.5)
    ap.add_argument("--min-ratio", type=float, default=2.0)
    a = ap.parse_args(argv)
    moving = trimesh.load(a.moving, force="mesh")
    target = trimesh.load(a.target, force="mesh")
    out = align(moving, target, (False,) if a.no_mirror else (False, True), a.trim, a.samples_moving,
                a.samples_target, a.max_rms, a.min_ratio)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=2))
    print({k: out[k] for k in ("mirror_scan_x", "trimmed_rms_mm", "median_mm", "p90_mm", "second_best_rms_mm",
                               "loss_ratio_second_over_best", "reliable")})
    if not out["reliable"]:
        print("NOT RELIABLE: low confidence alignment, use section measurements instead")
    return 0 if out["reliable"] else 1


if __name__ == "__main__":
    sys.exit(main())
