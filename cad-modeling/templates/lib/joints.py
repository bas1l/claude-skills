"""Reusable magnetic joint library (build123d): a load-carrying tongue and recess, plus a swappable magnet carrier.

Design rule behind it: small magnets cannot carry a structural load (a ring magnet pulls a few newtons; a 25x7 disc
about 70 times more). So GEOMETRY CARRIES THE LOAD and the magnets only hold the joint closed:

  - TONGUE (male boss): a square boss with one chamfered corner key (makes the joint one-way) rising from the section
    face. Its top carries a dovetail slot for the carrier. RECESS (female cutter): the matching pocket in the receiver,
    2 x boss_clearance larger, with the same slot in its floor. The boss in the recess takes shear, bending and twist.
  - CARRIER: a separate printed part, the SAME part on both sides of a joint, sliding into the dovetail slot (friction fit,
    push-out hole through the stop wall). Its face holds glue pockets for ring magnets (centre pin through the ring hole,
    annular glue-relief groove) or one disc pocket, plus an engraved polarity mark ('+' = glue N out, '-' = glue S out).
  - ENVELOPE: the slot size (carrier_l x carrier_w x carrier_t) is a constant of the spec, sized from the LARGEST disc that
    must ever fit. Any smaller carrier fits every slot, so a stronger magnet can replace a weak one without reprinting sections.

Frames. Carrier frame: origin at the centre of the carrier face, +Z out of the face, body at z in [-T, 0], slide direction
along X (stop wall at +X). Joint frame of a section: origin at the centre of the joint face plane, +Z = direction in which
the boss rises (male) or the recess goes into the receiver (female). Two RigidJoints whose frames coincide seat the boss.

Everything is parameterised by `JointSpec`; no project module is imported. Build the spec from params.py values and from the
magnets actually on hand (config/cad.yaml `magnets_on_hand`, via `presets_from_config`). Clearances are PLA starting points:
validate with a printed coupon.

Usage:
    from joints import JointSpec, geometry, carrier, male_boss, female_cutter, estimate_retention, magnet_budget
    spec = JointSpec(preset="disc20x5")
    g = geometry(spec); c = carrier(spec); boss = male_boss(spec); cut = female_cutter(spec)
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from math import atan2, degrees, radians, sqrt, tan

from build123d import Align, Box, Cylinder, Location, Part, Plane, Polyline, Pos, Rot, extrude, make_face

MIN = (Align.CENTER, Align.CENTER, Align.MIN)


@dataclass(frozen=True)
class MagnetSpec:
    name: str
    od: float                     # outer diameter
    id: float                     # inner diameter, 0 for a disc
    h: float                      # height of one magnet
    grade: str = "?"
    pull_n: float | None = None   # rated holding force on iron, N (vendor figure; None = unknown)
    mass_g: float | None = None
    diametral_clearance: float = 0.20   # glue pocket diameter = od + this (PLA starting point)

    @staticmethod
    def from_dict(d: dict) -> "MagnetSpec":
        """From a config/cad.yaml `magnets_on_hand` entry."""
        return MagnetSpec(d["name"], float(d["od_mm"]), float(d.get("id_mm", 0.0) or 0.0), float(d["h_mm"]),
                          str(d.get("grade", "?")), d.get("pull_n"), d.get("mass_g"),
                          float(d.get("diametral_clearance_mm", 0.30 if not d.get("id_mm") else 0.20)))


# Generic disc presets (sizes people actually buy). Rated force unknown unless a datasheet says otherwise.
DISC_PRESETS = {
    "disc15x4": MagnetSpec("disc 15x4", 15.0, 0.0, 4.0, diametral_clearance=0.30),
    "disc20x5": MagnetSpec("disc 20x5", 20.0, 0.0, 5.0, diametral_clearance=0.30),
    "disc25x7": MagnetSpec("disc 25x7", 25.0, 0.0, 7.0, diametral_clearance=0.30),
    "disc30x4": MagnetSpec("disc 30x4", 30.0, 0.0, 4.0, diametral_clearance=0.30),   # too wide for the default envelope
}


def presets_from_config(cfg: dict) -> dict:
    """Disc presets plus the magnets on hand, keyed by a short slug (the name with non-alphanumerics removed)."""
    out = dict(DISC_PRESETS)
    for d in cfg.get("magnets_on_hand") or []:
        m = MagnetSpec.from_dict(d)
        out["".join(ch for ch in m.name if ch.isalnum())] = m
    return out


@dataclass(frozen=True)
class JointSpec:
    presets: dict = field(default_factory=lambda: dict(DISC_PRESETS))
    preset: str = "disc20x5"
    n_positions: int = 1            # magnet positions per carrier: 1, 2 or 4
    stack: int = 1                  # magnets stacked per position
    variants: dict = field(default_factory=dict)   # name -> (preset|None, n_positions|None, stack|None); default variant = the spec

    pocket_web: float = 1.6         # wall between neighbouring pockets (4 perimeters at 0.4 mm)
    pocket_min_wall: float = 1.2    # minimum wall around pockets and slot
    magnet_proud: float = 0.05      # pocket depth = stack height - this: magnets sit slightly proud
    pin_diametral_clearance: float = 0.30   # centre pin diameter = ring ID - this
    pin_below_face: float = 0.30
    glue_groove_w: float = 0.8
    glue_groove_d: float = 0.3
    magnet_gap_total: float = 0.40  # gap or skin between facing magnets, 0.2-0.4 mm
    boss_top_clearance: float = 0.20

    carrier_l: float = 28.0         # along the slide direction (local X)
    carrier_w: float = 28.0         # width at the carrier face (local Y)
    carrier_t: float = 8.5          # thickness (local Z)
    dovetail_deg: float = 15.0      # flank angle; the carrier widens away from the face
    slot_clearance: float = 0.12    # per side, friction fit [ESTIMATE]: tune with a print
    stop_clearance: float = 0.15
    floor_clearance: float = 0.20
    access_hole_d: float = 2.4      # push-out pin hole through the stop wall
    mark_size: float = 4.0
    mark_depth: float = 0.4

    boss_size: float = 37.0         # square tongue
    boss_floor: float = 1.5         # plastic under the slot floor
    boss_min_height: float = 10.0   # tongue engagement depth; sets angular play = 2*boss_clearance/height
    boss_clearance: float = 0.20    # per side, tongue in recess [ESTIMATE]
    key_chamfer: float = 3.5        # corner key leg, one corner only

    # inputs of estimate_retention (all ESTIMATES unless the user measured them)
    est_section_mass_g: float = 160.0
    est_lever_mm: float = 150.0
    est_accel_g: float = 3.0
    est_gap_derating: float = 0.6   # fraction of on-iron rating left at a ~0.4 mm gap between two small magnets
    est_stack_efficiency: float = 1.0   # k stacked = k x single (optimistic for thick stacks)


@dataclass(frozen=True)
class CarrierGeometry:
    variant: str
    magnet: MagnetSpec
    stack: int
    n_pos: int
    pocket_d: float
    pocket_depth: float
    pin_d: float
    positions: tuple
    pocket_wall_min: float          # smallest wall from a pocket to the carrier edge at the face


@dataclass(frozen=True)
class JointGeometry:
    carrier: CarrierGeometry
    boss: float
    boss_h: float
    recess_depth: float
    recess_each: float              # carrier face below the joint face, per side
    slot_depth: float
    w_bot: float                    # carrier width at its bottom (dovetail)
    receiver_min_thickness: float


def carrier_geometry(spec: JointSpec, variant: str = "default") -> CarrierGeometry:
    preset, n, stack = spec.variants.get(variant, (None, None, None)) if variant != "default" else (None, None, None)
    mag = spec.presets[preset or spec.preset]
    n, stack = n or spec.n_positions, stack or spec.stack
    pocket_d = mag.od + mag.diametral_clearance
    pocket_depth = stack * mag.h - spec.magnet_proud
    pitch = pocket_d + spec.pocket_web
    layouts = {1: [(0, 0)], 2: [(0, -pitch / 2), (0, pitch / 2)],
               4: [(-pitch / 2, -pitch / 2), (pitch / 2, -pitch / 2), (-pitch / 2, pitch / 2), (pitch / 2, pitch / 2)]}
    pos = tuple(layouts[n])
    ex = max(abs(x) for x, _ in pos) + pocket_d / 2
    ey = max(abs(y) for _, y in pos) + pocket_d / 2
    wall = min(spec.carrier_l / 2 - ex, spec.carrier_w / 2 - ey)
    pin_d = max(0.0, mag.id - spec.pin_diametral_clearance) if mag.id > 0 else 0.0
    return CarrierGeometry(variant, mag, stack, n, pocket_d, pocket_depth, pin_d, pos, wall)


def w_bottom(spec: JointSpec) -> float:
    return spec.carrier_w + 2 * spec.carrier_t * tan(radians(spec.dovetail_deg))


def geometry(spec: JointSpec, variant: str = "default") -> JointGeometry:
    cg = carrier_geometry(spec, variant)
    recess_each = (spec.magnet_gap_total - spec.boss_top_clearance) / 2.0 + spec.magnet_proud
    slot_depth = recess_each + spec.carrier_t + spec.floor_clearance
    boss_h = max(slot_depth + spec.boss_floor, spec.boss_min_height)
    recess_depth = boss_h + spec.boss_top_clearance
    return JointGeometry(cg, spec.boss_size, boss_h, recess_depth, recess_each, slot_depth, w_bottom(spec),
                         recess_depth + slot_depth + spec.boss_floor)


# ---------------------------------------------------------------------------------------------------------------
# Carrier
# ---------------------------------------------------------------------------------------------------------------
def _trapezoid_prism(w_top: float, w_bot: float, depth: float, length: float, x0: float) -> Part:
    """Prism along X from x0 to x0+length; cross-section in YZ: width w_top at z = 0, w_bot at z = -depth."""
    pts = [(-w_top / 2, 0), (w_top / 2, 0), (w_bot / 2, -depth), (-w_bot / 2, -depth)]
    pl = Plane(origin=(x0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))     # local x -> world Y, local y -> world Z
    face = make_face(Polyline(*[pl.from_local_coords((u, v)) for (u, v) in pts], close=True))
    return extrude(face, amount=length, dir=(1, 0, 0))


def carrier(spec: JointSpec, variant: str = "default", mark: str = "+") -> Part:
    """The magnet carrier. mark '+' = glue the N pole out, '-' = glue the S pole out (the sister carrier)."""
    cg = carrier_geometry(spec, variant)
    body = _trapezoid_prism(spec.carrier_w, w_bottom(spec), spec.carrier_t, spec.carrier_l, -spec.carrier_l / 2)
    for (x, y) in cg.positions:
        floor = -cg.pocket_depth
        body -= Pos(x, y, floor) * Cylinder(cg.pocket_d / 2, cg.pocket_depth + 1, align=MIN)
        if cg.pin_d:                                               # ring: centre pin plus a glue relief annulus
            top = -spec.pin_below_face
            body += Pos(x, y, floor - 0.3) * Cylinder(cg.pin_d / 2, top - floor + 0.3, align=MIN)
            r_mid = (cg.pin_d / 2 + cg.pocket_d / 2) / 2
            ring = Cylinder(r_mid + spec.glue_groove_w / 2, spec.glue_groove_d + 0.01, align=MIN) \
                - Cylinder(r_mid - spec.glue_groove_w / 2, spec.glue_groove_d + 0.01, align=MIN)
            body -= Pos(x, y, floor - spec.glue_groove_d) * ring
        else:                                                      # disc: cross relief grooves in the floor
            for ang in (0, 90):
                body -= Pos(x, y, floor - spec.glue_groove_d) * Rot(0, 0, ang) * Box(
                    cg.pocket_d * 0.8, spec.glue_groove_w, spec.glue_groove_d + 0.01, align=MIN)
    m, d = spec.mark_size, spec.mark_depth                          # polarity mark engraved at a corner of the face
    mx, my = -spec.carrier_l / 2 + 3.0, -spec.carrier_w / 2 + 3.0
    body -= Pos(mx, my, -d) * Box(m, 0.8, d + 0.01, align=MIN)
    if mark == "+":
        body -= Pos(mx, my, -d) * Box(0.8, m, d + 0.01, align=MIN)
    body.label = f"carrier_{variant}{mark}"
    return body


def carrier_slot_cutter(spec: JointSpec) -> Part:
    """Slot in carrier coordinates (face plane z = 0): open end at -X, stop wall at +X, plus the push-out access hole."""
    c = spec.slot_clearance
    d = spec.carrier_t + spec.floor_clearance
    up = 1.5                                                    # continue above the carrier face
    t = tan(radians(spec.dovetail_deg))
    w_top = spec.carrier_w + 2 * c
    w_b = w_bottom(spec) + 2 * c + 2 * spec.floor_clearance * t
    w_up = w_top - 2 * up * t
    x_stop = spec.carrier_l / 2 + spec.stop_clearance
    length = x_stop + 80.0
    pts = [(-w_up / 2, up), (w_up / 2, up), (w_b / 2, -d), (-w_b / 2, -d)]
    pl = Plane(origin=(-80.0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    face = make_face(Polyline(*[pl.from_local_coords(p) for p in pts], close=True))
    cut = extrude(face, amount=length, dir=(1, 0, 0))
    hole = Pos(x_stop - 0.01, 0, -spec.carrier_t / 2) * Rot(0, 90, 0) * Cylinder(
        spec.access_hole_d / 2, 20.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return cut + hole


# ---------------------------------------------------------------------------------------------------------------
# Tongue and recess
# ---------------------------------------------------------------------------------------------------------------
def _key_cutter(h: float, leg: float, offset: float, height: float, z0: float) -> Part:
    """Prism removing the (+x,+y) corner of a square of half-size h, with the cut line moved out by `offset`."""
    big = 80.0
    u0 = (2 * h - leg) / sqrt(2) + offset
    dd = u0 + big / 2
    return Pos(dd / sqrt(2), dd / sqrt(2), z0) * Rot(0, 0, 45) * Box(big, big, height, align=MIN)


def carrier_location_male(spec: JointSpec, g: JointGeometry) -> Location:
    return Location((0, 0, g.boss_h - g.recess_each))


def carrier_location_female(spec: JointSpec, g: JointGeometry) -> Location:
    return Location((0, 0, g.recess_depth + g.recess_each), (180, 0, 0))     # flipped: its face looks at the male


def male_boss(spec: JointSpec, g: JointGeometry | None = None) -> Part:
    """Boss with slot; root at z = 0, top at z = boss_h."""
    g = g or geometry(spec)
    boss = Box(g.boss, g.boss, g.boss_h, align=MIN)
    boss -= _key_cutter(g.boss / 2, spec.key_chamfer, 0.0, g.boss_h + 1, -0.5)
    boss -= carrier_location_male(spec, g) * carrier_slot_cutter(spec)
    return boss


def female_cutter(spec: JointSpec, g: JointGeometry | None = None) -> Part:
    """Recess + slot to subtract from the receiver (material at z > 0, face z = 0)."""
    g = g or geometry(spec)
    c = spec.boss_clearance
    h = g.boss / 2 + c
    cut = Pos(0, 0, -1) * Box(2 * h, 2 * h, g.recess_depth + 1, align=MIN)
    cut -= _key_cutter(h, spec.key_chamfer, c * (1 - sqrt(2)), g.recess_depth + 3, -1.5)
    cut += carrier_location_female(spec, g) * carrier_slot_cutter(spec)
    return cut


# ---------------------------------------------------------------------------------------------------------------
# Estimates (labelled as such: they are not measurements)
# ---------------------------------------------------------------------------------------------------------------
def estimate_retention(spec: JointSpec, variant: str = "default", mass_g: float | None = None,
                       lever_mm: float | None = None, accel_g: float | None = None,
                       derating: float | None = None) -> dict:
    """ESTIMATE ONLY. Retention vs bending moment: pull-off force and bending-moment capacity of the magnets on one
    carrier pair compared with a load, and the tongue's bearing force and angular play.

    Assumptions (all in JointSpec, all unverified until pulled on a real print):
      - the rated holding force ON IRON times the magnet count stands in for the magnet-to-magnet pull;
      - the gap between facing magnets (magnet_gap_total plus the proud height) leaves `est_gap_derating` of it;
      - the joint opens about the boss edge: each position contributes F_pos x its distance to that edge;
      - load = est_section_mass_g at est_lever_mm under est_accel_g.
    A moment_ratio below 1 means the magnets alone cannot hold the load: that is expected, geometry carries it.
    """
    g = geometry(spec, variant)
    cg = g.carrier
    mass_g = spec.est_section_mass_g if mass_g is None else mass_g
    lever_mm = spec.est_lever_mm if lever_mm is None else lever_mm
    accel_g = spec.est_accel_g if accel_g is None else accel_g
    derating = spec.est_gap_derating if derating is None else derating
    weight_n = mass_g / 1000.0 * 9.81 * accel_g
    m_load = weight_n * lever_mm / 1000.0
    out = {"variant": variant, "magnet": cg.magnet.name, "stack": cg.stack, "positions": cg.n_pos,
           "magnets_per_carrier": cg.n_pos * cg.stack, "load_weight_N_at_accel": weight_n, "moment_load_Nm": m_load,
           "tongue_height_mm": g.boss_h, "tongue_bearing_force_N": m_load * 1000.0 / g.boss_h,
           "angular_play_deg": degrees(atan2(2 * spec.boss_clearance, g.boss_h)),
           "tip_play_mm_at_lever": lever_mm * 2 * spec.boss_clearance / g.boss_h, "estimate": True}
    if cg.magnet.pull_n is None:
        out["note"] = "no rated force known for this magnet"
        return out
    f_pos = cg.magnet.pull_n * cg.stack * spec.est_stack_efficiency * derating
    m_x = sum(f_pos * (x + g.boss / 2) for (x, _) in cg.positions) / 1000.0
    m_y = sum(f_pos * (y + g.boss / 2) for (_, y) in cg.positions) / 1000.0
    out.update(force_per_position_N=f_pos, pull_off_total_N=f_pos * cg.n_pos,
               pull_off_over_load_weight=f_pos * cg.n_pos / weight_n,
               moment_capacity_Nm=min(m_x, m_y), moment_ratio=min(m_x, m_y) / m_load)
    return out


def magnet_budget(spec: JointSpec, n_carriers: int, on_hand: dict, variant: str = "default") -> dict:
    """Count magnets NEEDED against magnets OWNED. on_hand: {preset key: count}. Do this before committing to a layout
    (for example 8 carriers x 4 positions x 2 stacked = 64 rings against 40 owned does not work)."""
    cg = carrier_geometry(spec, variant)
    key = spec.variants.get(variant, (None,))[0] or spec.preset
    need = n_carriers * cg.n_pos * cg.stack
    have = int(on_hand.get(key, 0))
    return dict(preset=key, needed=need, owned=have, short=max(0, need - have), ok=need <= have)


if __name__ == "__main__":
    s = JointSpec()
    g = geometry(s)
    print(f"boss {g.boss}x{g.boss}x{g.boss_h:.2f}, recess depth {g.recess_depth:.2f}, slot depth {g.slot_depth:.2f}, "
          f"w_bot {g.w_bot:.2f}, receiver min thickness {g.receiver_min_thickness:.1f}")
    c = carrier(s)
    bb = c.bounding_box()
    print(f"carrier bbox {bb.size.X:.1f}x{bb.size.Y:.1f}x{bb.size.Z:.1f} valid={c.is_valid}")
    print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in estimate_retention(s).items()})
