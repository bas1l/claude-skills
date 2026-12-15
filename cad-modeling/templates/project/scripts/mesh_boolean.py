"""Boolean union / difference of two meshes through manifold3d; saves the results and checks they are watertight.
Usage: mesh_boolean.py a.stl b.stl out_prefix        -> out_prefix_union.stl, out_prefix_difference.stl
Use it to combine a Blender organic shell with a B-rep part, or to cut a part from another as a mesh check."""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cad"))
from common import load_mesh, to_manifold  # noqa: E402


def to_trimesh(man) -> trimesh.Trimesh:
    mm = man.to_mesh()
    return trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts), process=False)   # process=True re-merges vertices and can break a manifold result


def main(a, b, prefix) -> int:
    ma, mb = to_manifold(load_mesh(a)), to_manifold(load_mesh(b))
    ok = True
    for name, r in (("union", ma + mb), ("difference", ma - mb)):
        t = to_trimesh(r)
        path = f"{prefix}_{name}.stl"
        t.export(path)
        wt = bool(t.is_watertight)
        print(f"{name}: volume {t.volume:.2f} mm3, watertight={wt}, faces={len(t.faces)} -> {path}")
        ok &= wt
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
