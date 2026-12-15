"""Keep-out solids: regions printed parts must not enter (a trigger finger, an LED, a cable, a service door).

Defined in params.KEEPOUTS as boxes (conservative), each with a hard/soft flag and an `enabled` switch. Soft zones are a
preference: reported, never failing. Flip a zone off in params when the user decides it is not needed (for example
"batteries are swapped with the part removed, so the door is not a keep-out").
"""
from __future__ import annotations

from dataclasses import dataclass

import trimesh
from build123d import Box, Color, Part, Pos

import params as P


@dataclass
class Keepout:
    name: str
    solid: Part
    soft: bool
    note: str
    box: tuple          # (x0, x1, y0, y1, z0, z1) in the project frame, after mirroring


def _oriented(box, mirror_x: bool, hand: str | None):
    x0, x1, y0, y1, z0, z1 = box
    if mirror_x and P.sx(hand) == -1:
        x0, x1 = -x1, -x0
    return (x0, x1, y0, y1, z0, z1)


def keepouts(hand: str | None = None, include_soft: bool = True) -> list[Keepout]:
    out = []
    for row in P.KEEPOUTS:
        if not row.get("enabled", True) or (row["soft"] and not include_soft):
            continue
        b = _oriented(row["box"], row.get("mirror_x", False), hand)
        x0, x1, y0, y1, z0, z1 = b
        solid = Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)
        solid.label = f"keepout_{row['name']}"
        solid.color = Color("orange", 0.2) if row["soft"] else Color("red", 0.25)
        out.append(Keepout(row["name"], solid, row["soft"], row.get("note", ""), b))
    return out


def keepout_mesh(k: Keepout) -> trimesh.Trimesh:
    x0, x1, y0, y1, z0, z1 = k.box
    m = trimesh.creation.box(extents=(x1 - x0, y1 - y0, z1 - z0))
    m.apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return m
