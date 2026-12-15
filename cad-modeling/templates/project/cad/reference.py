"""Reference meshes, loaded for FIT CHECKS AND DISPLAY ONLY. They are never printed geometry.

Why: downloaded models and scans usually carry non-commercial licences and are low-poly or noisy (+/-2 mm is
typical for render assets). Measure them, design your own geometry around the numbers, record the licence.

ONE DOCUMENTED FRAME. Every reference is returned in the project frame defined in params.py. Write the frame
definition there (origin, axis directions, handedness) before adding a file reference, and say per reference what
transform brings it there:
  - mirror_x      flip handedness. CHECK THE x-BOUNDS AGAINST THE OTHER HAND: a download named "right" can be left-handed.
  - align_json    rigid transform {"R": 3x3, "t": 3, "mirror_scan_x": bool} written by scripts/align_scan.py
                  (trust it only with a low rms and a clear second-best ratio, see references/lessons.md).
Registry: params.REFERENCES (name -> dict). Each download lives in its own folder with a SOURCE.txt (url, date, licence).
"""
from __future__ import annotations

import json
from functools import lru_cache

import numpy as np
import trimesh

import params as P
from common import OUTPUTS, ROOT


def _mirror_x(m: trimesh.Trimesh) -> trimesh.Trimesh:
    m = m.copy()
    m.vertices = m.vertices * np.array([-1.0, 1.0, 1.0])
    m.invert()                      # keep outward normals after the reflection
    return m


@lru_cache(maxsize=None)
def load_reference(name: str) -> trimesh.Trimesh:
    """Reference `name` as a trimesh in the project frame."""
    ref = P.REFERENCES[name]
    if ref["kind"] == "box":
        return trimesh.creation.box(extents=ref["size"])
    m = trimesh.load(str(ROOT / ref["path"]), force="mesh")
    if ref.get("align_json"):
        a = json.loads((ROOT / ref["align_json"]).read_text())
        v = m.vertices.copy()
        if a.get("mirror_scan_x"):
            v[:, 0] *= -1
        m = trimesh.Trimesh(v @ np.array(a["R"]).T + np.array(a["t"]), m.faces.copy(), process=False)
        if a.get("mirror_scan_x"):
            m.invert()
    if ref.get("mirror_x"):
        m = _mirror_x(m)
    return m


def closed_standin(name: str) -> trimesh.Trimesh:
    """A closed mesh for inside/outside tests: the mesh itself if watertight, else its convex hull (overestimates
    concavities: only use the hull where the real part is convex)."""
    m = load_reference(name)
    if m.is_watertight or P.REFERENCES[name].get("closed_standin") != "hull":
        return m
    return m.convex_hull


def reference_shape(name: str, max_faces: int = 6000):
    """Display copy as a build123d shape (decimated mesh, or a Box for synthetic references)."""
    from build123d import Box, Color, Compound, Mesher
    ref = P.REFERENCES[name]
    if ref["kind"] == "box":
        s = Box(*ref["size"])
    else:
        m = load_reference(name)
        if len(m.faces) > max_faces:
            m = m.simplify_quadric_decimation(face_count=max_faces)       # needs fast-simplification
        OUTPUTS.mkdir(exist_ok=True)
        tmp = OUTPUTS / "_ref_tmp.stl"
        m.export(str(tmp))
        shapes = Mesher().read(str(tmp))
        s = Compound(shapes if isinstance(shapes, list) else [shapes])
    s.label = f"ref_{name}"
    s.color = Color("black", 0.4)
    return s
