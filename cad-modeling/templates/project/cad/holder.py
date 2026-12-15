"""SAMPLE PART: replace with the real design. A U-shaped holder that grips a box-shaped component from below and
the sides, open on top. Shows the conventions every part module follows:

  - every number comes from params.py (no literals except geometry-only constants),
  - build() returns a build123d Part with a label,
  - RigidJoints mark how the part attaches to its neighbours (see assembly.py).
"""
from __future__ import annotations

from build123d import Box, Location, Part, Pos, RigidJoint

import params as P


def build() -> Part:
    cx, cy, cz = P.COMPONENT_SIZE
    c, w = P.CLEARANCE, P.WALL
    top = cz / 2                                    # holder rim is flush with the component top
    cav_bottom = -cz / 2 - c                        # cavity floor
    bottom = cav_bottom - P.HOLDER_FLOOR
    body = Pos(0, 0, (top + bottom) / 2) * Box(cx + 2 * (c + w), cy + 2 * (c + w), top - bottom)
    cav_h = (top + 1.0) - cav_bottom                # cut 1 mm past the rim so the top is open
    cavity = Pos(0, 0, (cav_bottom + top + 1.0) / 2) * Box(cx + 2 * c, cy + 2 * c, cav_h)
    part = body - cavity
    part.label = "holder"
    RigidJoint("ref_seat", to_part=part, joint_location=Location((0, 0, 0)))   # where the component's origin sits
    return part


if __name__ == "__main__":
    p = build()
    bb = p.bounding_box()
    print(f"holder valid={p.is_valid} volume={p.volume:.0f} mm3 bbox {bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f}")
