"""Every dimension, clearance and option of this project, in one place (mm unless stated). Single source of truth.

Source tags: put one on every value (comment), so a number's trust is visible without searching.
  [MEASURED]  measured by this project (say on what: caliper, scan section, reference model) and when
  [PUBLISHED] published figure (datasheet, spec page, manufacturer); name the source in docs/
  [MODEL]     taken from a downloaded reference model (state its tolerance and licence)
  [USER]      decision or datum given by the user
  [ESTIMATE]  assumption of this project, not measured; list it in docs/ with how to validate it
Nothing is copied geometry: numbers are measurements and decisions.

FRAMES. State here, once, which frame the numbers are in and how handed variants derive from it.
  world frame: ...      (replace this line)
"""
from __future__ import annotations

from common import load_config, usable_bed

# ---------------------------------------------------------------------------------------------------------
# Hand / variant switch. Build the handed variant from ONE parameter set by mirroring, never from mirrored scans.
# ---------------------------------------------------------------------------------------------------------
HAND = "R"                      # [USER] "R" or "L"; ask the user, do not assume


def sx(hand: str | None = None) -> int:
    """Sign applied to model-frame x to get the frame of `hand` (right = -1 when the model frame is left-handed)."""
    return -1 if (hand or HAND).upper() == "R" else 1


# ---------------------------------------------------------------------------------------------------------
# Printing, clearances, walls. PLA starting points: validate each with a printed coupon before trusting it.
# ---------------------------------------------------------------------------------------------------------
CLEARANCE = 0.35                # [ESTIMATE] per side, snug handheld-cradle fit in PLA
PRESS_CLEARANCE_DIAMETRAL = 0.20  # [ESTIMATE] diametral, press or glue pockets
WALL = 3.0                      # [USER] design wall
MIN_WALL = 1.2                  # [USER] hard minimum enforced by the checks (about 3 perimeters at 0.4 mm)
FILAMENT_DENSITY = 1.24         # g/cm3, PLA [PUBLISHED]
SOLID_FRACTION = 0.45           # [ESTIMATE] shells plus ~30 % infill; mass is only good to +/-30 %

# ---------------------------------------------------------------------------------------------------------
# Printer: from config/cad.yaml (seeded from the private profile). Do not type machine values here.
# ---------------------------------------------------------------------------------------------------------
_cfg = load_config()
BED = usable_bed(_cfg)          # (x, y, z) usable volume after the bed offset, or None if no printer is configured
MIN_WALL = float((_cfg.get("check") or {}).get("min_wall_mm", MIN_WALL))

# ---------------------------------------------------------------------------------------------------------
# Sample part (replace with the real design): a U-shaped holder for a box-shaped component.
# ---------------------------------------------------------------------------------------------------------
COMPONENT_SIZE = (30.0, 20.0, 10.0)   # [USER] size of the component the holder grips (the reference box)
HOLDER_FLOOR = WALL                   # floor under the component

# ---------------------------------------------------------------------------------------------------------
# References: third-party or scanned meshes, FIT CHECKS ONLY, never printed geometry.
# kind "box": synthetic stand-in built from size. kind "file": a mesh file; record licence and source, one
# folder per download. mirror_x flips handedness; align_json is the output of scripts/align_scan.py.
# ---------------------------------------------------------------------------------------------------------
REFERENCES = {
    "component": dict(kind="box", size=COMPONENT_SIZE, licence="n/a (synthetic)", source="project"),
    # "scan": dict(kind="file", path="data/reference/<folder>/model.stl", mirror_x=False, align_json=None,
    #              licence="<exact licence>", source="<url, date>", closed_standin="hull"),
}

# ---------------------------------------------------------------------------------------------------------
# Keep-out solids (boxes: x0, x1, y0, y1, z0, z1). hard = must stay empty; soft = preference, reported only.
# `enabled` is the switch. mirror_x makes a zone follow the HAND variant.
# ---------------------------------------------------------------------------------------------------------
KEEPOUTS = [
    dict(name="clearance_above", box=(-20.0, 20.0, -14.0, 14.0, COMPONENT_SIZE[2] / 2 + 0.5, COMPONENT_SIZE[2] / 2 + 15.0),
         soft=False, enabled=True, mirror_x=False, note="space a hand or cable needs above the component"),
]

# ---------------------------------------------------------------------------------------------------------
# Printable parts and their print rotation (degrees about x, y, z), applied before centring on the bed.
# ---------------------------------------------------------------------------------------------------------
PRINT_ROTATIONS = {"holder": (0, 0, 0)}

# ---------------------------------------------------------------------------------------------------------
# Fit checks (scripts/check_fit.py). (part, reference) pairs; gap = distance from the part surface to the
# reference over the contact region (part surface within GAP_CAPTURE_MM of the reference), negative = penetration.
# ---------------------------------------------------------------------------------------------------------
FIT_PAIRS = [("holder", "component")]
INTERFERENCE_TOL_MM3 = 5.0      # [ESTIMATE] below this counts as mesh noise
GAP_TARGET = (0.2, 0.6)         # [USER] wanted min..max gap over the contact region
GAP_CAPTURE_MM = 1.5            # surface points farther than this from the reference are not "contact region"
GAP_MIN_PASS = 0.0              # the check fails if any contact-region gap is below this (penetration)
FIT_TEST_HEIGHT = 18.0          # [USER] height of the coupon cut from a part (15-20 mm)
