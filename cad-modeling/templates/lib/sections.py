"""Lofted-section cavity and snap-lip retention: the pattern for gripping an organic or irregular part (a handle, a
bottle, a tool body) with a printed cradle.

WHY NOT A PLAIN ELLIPSE. A real handle section is not an ellipse: it is rounded-rectangular, tilted and slightly bent.
A plain axis-aligned ellipse through the bounding extents interfered by hundreds of mm3 and gapped by up to 0.9 mm where
a tilted, bent superellipse did not. So each station is a BENT SUPERELLIPSE in a tilted frame:

    u = a * sign(cos t) * |cos t|^(2/n)        v = b * sign(sin t) * |sin t|^(2/n) - bend * u^2
    rotated by theta about the station centre (cx, cy)       row = (z, cx, cy, a, b, theta_deg, n, bend)

n = 2 is an ellipse, larger n is boxier; `bend` bows the centre line (v -> v - bend*u^2, 1/mm). Stations are lofted along z.
The cavity is the loft grown by CLEARANCE per side; the shell is the loft grown by CLEARANCE + WALL.

SNAP-LIP RETENTION. The open side (-y) is cut off along a lip line chosen so the opening chord is `overhang` per side
narrower than the widest chord of the part. The part is pressed in from the open side, the two arms flex apart by about
2 x overhang, and the lip then holds it. Why this choice: works with any section, needs no extra parts, leaves the front
free, one parameter. Limits: the taper wedges the part against motion toward the narrow end only; motion the other way is
held by the lip and friction. PLA arm flex of 0.5 mm over a free length of ~25 mm is far below the elastic limit
(ESTIMATE); snap force and holding force are untested until a coupon is printed (cad/fit_test.py). Try overhang 0.3-0.8.

HANDED VARIANTS. Build the other hand from the same rows with sign = -1 (x negated when the points are made); never
mirror a scan.

CLI (fit your own stations to measured geometry):
    python sections.py fit --mesh a.stl [--mesh b.stl] --z 28 34 40 46 [--guess cx cy theta a b n bend]
    python sections.py measure --mesh a.stl --z 28 34 40
`fit` takes the convex hull of the z-plane section points of all meshes (their union), least-squares fits a bent
superellipse that hugs the hull from outside (poking inside the hull is punished 5x), and prints rows for params.py.
"""
from __future__ import annotations

import argparse

import numpy as np

NPTS = 96


def section_points(row, sign: int = 1, grow: float = 0.0, m: int = NPTS) -> np.ndarray:
    """Closed curve of a station (m x 2), grown by `grow` mm on both half axes; x multiplied by `sign`."""
    z, cx, cy, a, b, theta, n, bend = row
    a, b = a + grow, b + grow
    t = np.linspace(0, 2 * np.pi, m, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    u = a * np.sign(c) * np.abs(c) ** (2 / n)
    v = b * np.sign(s) * np.abs(s) ** (2 / n) - bend * u * u
    th = np.radians(theta)
    return np.column_stack([sign * (cx + u * np.cos(th) - v * np.sin(th)), cy + u * np.sin(th) + v * np.cos(th)])


def extended(rows, ext: float = 2.0):
    """Add stations `ext` mm beyond both ends by linear extrapolation, so cutters pass through the end planes."""
    r = np.array(rows, float)
    top = r[0] - (r[1] - r[0]) * ext / (r[1, 0] - r[0, 0])
    bot = r[-1] + (r[-1] - r[-2]) * ext / (r[-1, 0] - r[-2, 0])
    return [tuple(top)] + [tuple(x) for x in r] + [tuple(bot)]


def _wire(z, pts):
    from build123d import Edge, Vector, Wire
    return Wire([Edge.make_spline([Vector(float(x), float(y), float(z)) for x, y in pts], periodic=True)])


def loft(rows, sign: int = 1, grow: float = 0.0):
    """Smooth loft solid through the stations (build123d Solid)."""
    from build123d import Solid
    return Solid.make_loft([_wire(r[0], section_points(r, sign, grow)) for r in rows], ruled=False)


def chord(pts: np.ndarray, y: float) -> float:
    """Horizontal chord of the closed polyline `pts` at height y (convex curve): xmax - xmin of the crossings."""
    p, q = pts, np.roll(pts, -1, axis=0)
    hit = ((p[:, 1] - y) * (q[:, 1] - y)) < 0
    t = (y - p[hit, 1]) / (q[hit, 1] - p[hit, 1])
    x = p[hit, 0] + t * (q[hit, 0] - p[hit, 0])
    return float(x.max() - x.min()) if len(x) >= 2 else 0.0


def lip_y(row, sign: int, clearance: float, overhang: float) -> float:
    """y of the lip plane for a station: cavity chord there = widest part chord - 2 x overhang (overhang <= 0: widest point)."""
    part = section_points(row, sign, 0.0, 720)
    cav = section_points(row, sign, clearance, 720)
    ys = np.linspace(part[:, 1].min() + 1.0, part[:, 1].max() - 1.0, 400)
    chords = np.array([chord(part, y) for y in ys])
    k = int(chords.argmax())
    y_wide = ys[k]
    if overhang <= 0:
        return float(y_wide)
    target = chords[k] - 2 * overhang
    lo, hi = cav[:, 1].min() + 0.5, y_wide                    # the chord grows with y from the open end up to y_wide
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if chord(cav, mid) < target else (lo, mid)
    return float((lo + hi) / 2)


def front_cutter(rows, sign: int, clearance: float, overhang: float):
    """Solid removing everything on the open (-y) side of the lip line, loft of one half-plane slab per station."""
    from build123d import Plane, Solid, Wire
    wires = []
    for r in rows:
        yc = lip_y(r, sign, clearance, overhang)
        pl = Plane(origin=(0, 0, r[0]), x_dir=(1, 0, 0), z_dir=(0, 0, 1))
        pts = [(-80, yc), (80, yc), (80, yc - 80), (-80, yc - 80)]
        wires.append(Wire.make_polygon([pl.from_local_coords(p) for p in pts], close=True))
    return Solid.make_loft(wires, ruled=True)


def cavity_solid(rows, clearance: float, sign: int = 1):
    """The cavity between the end stations (part + clearance), for gap measurements."""
    return loft(rows, sign, clearance)


def cradle_shell(rows, clearance: float, wall: float, overhang: float, sign: int = 1):
    """Open snap-lip cradle: loft(clearance + wall) - loft(clearance) - front cutter, clipped to the station range.
    Add your mounting plate or joint boss to the result; this function builds only the grip."""
    from build123d import Box, Pos
    ext = extended(rows)
    z0, z1 = rows[0][0], rows[-1][0]
    outer = loft(ext, sign, clearance + wall)
    shell = outer & (Pos(0, 0, (z0 + z1) / 2) * Box(400, 400, z1 - z0))
    shell = shell - loft(ext, sign, clearance)
    shell = shell - front_cutter(ext, sign, clearance, overhang)
    shell.label = "cradle_shell"
    return shell


# ---------------------------------------------------------------------------------------------------------------
# Fitting stations to measured geometry
# ---------------------------------------------------------------------------------------------------------------
def hull_signed(points: np.ndarray, hull_pts: np.ndarray) -> np.ndarray:
    """Signed distance of points to the convex polygon hull_pts (counter-clockwise): positive outside."""
    h = hull_pts
    e = np.roll(h, -1, axis=0) - h
    nrm = np.column_stack([e[:, 1], -e[:, 0]]) / np.linalg.norm(e, axis=1)[:, None]
    d = np.einsum("pek,ek->pe", points[:, None, :] - h[None, :, :], nrm)
    inside = (d <= 0).all(axis=1)
    l2 = (e ** 2).sum(1)
    t = np.clip(np.einsum("pek,ek->pe", points[:, None, :] - h[None, :, :], e) / l2, 0, 1)
    proj = h[None, :, :] + t[:, :, None] * e[None, :, :]
    dist = np.linalg.norm(points[:, None, :] - proj, axis=2).min(axis=1)
    return np.where(inside, -dist, dist)


def union_hull(meshes, z: float) -> np.ndarray:
    from scipy.spatial import ConvexHull
    pts = []
    for m in meshes:
        sec = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        pts.append(sec.vertices[:, :2])
    p = np.vstack(pts)
    return p[ConvexHull(p).vertices]


def fit_station(meshes, z: float, guess=None):
    """Fit one station to the union hull of the meshes' z-sections. Returns (row, residual distances: + = curve outside hull)."""
    from scipy.optimize import least_squares
    h = union_hull(meshes, z)
    c0 = h.mean(0)
    # x = (cx, cy, theta, a, b, n, bend)
    x0 = list(guess) if guess is not None else [c0[0], c0[1], 90.0, 0.5 * np.ptp(h[:, 1]), 0.5 * np.ptp(h[:, 0]), 2.4, 0.0]

    def curve(x):
        cx, cy, theta, a, b, n, bend = x
        return section_points((z, cx, cy, a, b, theta, n, bend))

    def res(x):
        d = hull_signed(curve(x), h)            # > 0: curve outside the hull (clearance, fine); < 0: hull pokes out
        return np.where(d < 0, 5.0 * d, d)

    lo = [c0[0] - 30, c0[1] - 30, 0.0, 1.0, 1.0, 1.8, -0.05]
    hi = [c0[0] + 30, c0[1] + 30, 180.0, 200.0, 200.0, 4.0, 0.05]
    r = least_squares(res, np.clip(x0, lo, hi), bounds=(lo, hi))
    d = hull_signed(curve(r.x), h)
    cx, cy, theta, a, b, n, bend = r.x
    return (z, float(cx), float(cy), float(a), float(b), float(theta), float(n), float(bend)), d


def measure(meshes, z: float):
    """Bounding half extents of the union hull at z: (cx, cy, half_x, half_y)."""
    h = union_hull(meshes, z)
    return ((h[:, 0].min() + h[:, 0].max()) / 2, (h[:, 1].min() + h[:, 1].max()) / 2,
            np.ptp(h[:, 0]) / 2, np.ptp(h[:, 1]) / 2)


def main(argv=None):
    import trimesh
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fit", "measure"])
    ap.add_argument("--mesh", action="append", required=True)
    ap.add_argument("--z", type=float, nargs="+", required=True)
    ap.add_argument("--guess", type=float, nargs=7, metavar=("CX", "CY", "THETA", "A", "B", "N", "BEND"))
    a = ap.parse_args(argv)
    meshes = [trimesh.load(p, force="mesh") for p in a.mesh]
    if a.cmd == "measure":
        for z in a.z:
            cx, cy, hx, hy = measure(meshes, z)
            print(f"z {z:6.1f}: centre ({cx:7.2f}, {cy:6.2f}) half extents x {hx:6.2f} y {hy:6.2f}")
        return
    print("rows for params: (z, cx, cy, a, b, theta_deg, n, bend)")
    for z in a.z:
        row, d = fit_station(meshes, z, a.guess)
        print("    (" + ", ".join(f"{v:.2f}" if i < 6 else f"{v:.4f}" for i, v in enumerate(row)) + "),"
              f"   # curve vs union hull: min {d.min():+.2f} max {d.max():+.2f} mean {d.mean():+.2f} mm")


if __name__ == "__main__":
    main()
