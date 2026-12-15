"""Shared plumbing for the CAD scripts: paths, config, mesh export and conversion. No design values here.

All machine-specific values (printer, tool paths, magnets on hand) live in config/cad.yaml, which the bootstrap
seeds from the user's private profile. Design values live in params.py.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import trimesh
import yaml

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = ROOT / "outputs"
PARTS_DIR = OUTPUTS / "parts"
CONFIG_PATH = ROOT / "config" / "cad.yaml"


def load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def usable_bed(cfg: dict | None = None):
    """Usable build volume (x, y, z) in mm = build volume minus the dead margin on the min side, or None if unknown."""
    cfg = cfg if cfg is not None else load_config()
    pr = cfg.get("printer") or {}
    bv = pr.get("build_volume_mm")
    if not bv:
        return None
    off = pr.get("bed_offset_mm") or [0, 0, 0]
    return tuple(float(b) - float(o) for b, o in zip(bv, off))


def fits_bed(extents, bed) -> tuple[bool, bool]:
    """(fits as oriented, fits in some axis-aligned orientation). (True, True) when no bed is configured."""
    if bed is None:
        return True, True
    asis = all(e <= b + 1e-9 for e, b in zip(extents, bed))
    rot = all(e <= b + 1e-9 for e, b in zip(sorted(extents), sorted(bed)))
    return asis, rot


def shape_to_mesh(shape, deflection: float = 0.01, angular: float = 0.1) -> trimesh.Trimesh:
    """build123d shape -> watertight trimesh, through Mesher (export_stl leaves unwelded faces)."""
    from build123d import Mesher
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "s.stl"
        m = Mesher()
        m.add_shape(shape, linear_deflection=deflection, angular_deflection=angular)
        m.write(str(path))
        mesh = trimesh.load(str(path), force="mesh")
    mesh.merge_vertices()
    return mesh


def export_part(shape, name: str, directory: Path | None = None, formats=("step", "stl", "3mf")) -> dict:
    """Write STEP (exact) plus Mesher STL/3MF (watertight). Returns {format: path}."""
    from build123d import Mesher, export_step
    directory = Path(directory or PARTS_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    out = {}
    for ext in formats:
        p = directory / f"{name}.{ext}"
        if ext == "step":
            export_step(shape, str(p))
        else:
            m = Mesher()
            m.add_shape(shape, linear_deflection=0.01, angular_deflection=0.1)
            m.write(str(p))
        out[ext] = p
    return out


def orient_for_print(shape, rotation=(0, 0, 0)):
    """Rotate (degrees about x, y, z), centre in x and y, put the lowest point on z = 0."""
    from build123d import Location, Pos
    s = shape.moved(Location((0, 0, 0), tuple(rotation))) if any(rotation) else shape
    bb = s.bounding_box()
    s = Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * s
    s.label = getattr(shape, "label", "")
    return s


def load_mesh(path) -> trimesh.Trimesh:
    m = trimesh.load(str(path), force="mesh")        # 3MF needs lxml
    if not isinstance(m, trimesh.Trimesh) or len(m.faces) == 0:
        raise ValueError(f"no mesh in {path}")
    m.merge_vertices()
    return m


def to_manifold(t: trimesh.Trimesh):
    import manifold3d as m3d
    return m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(t.vertices, np.float32),
                                 tri_verts=np.asarray(t.faces, np.uint32)))


def interference_volume(a: trimesh.Trimesh, b: trimesh.Trimesh) -> float:
    """Volume (mm3) of the intersection of two closed meshes, by manifold3d."""
    return float((to_manifold(a) ^ to_manifold(b)).volume())
