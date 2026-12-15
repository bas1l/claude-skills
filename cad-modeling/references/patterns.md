# Reusable patterns: joints, snap lip, lofted-section cavity

Optional libraries copied into a project by `bootstrap_cad_project.py --with joints,sections` (as `cad/joints.py` and `cad/sections.py`). Both are self-contained: they import nothing from the project and take every value as an argument.

## Contents
- Magnetic joint (`joints.py`)
- Retention estimate and magnet budget
- Snap-lip retention (`sections.py`)
- Lofted-section cavity (`sections.py`)
- Fitting stations to measured geometry

## Magnetic joint (`joints.py`)

Principle: geometry carries the load, magnets only retain. A ring magnet pulls a few newtons; a 25x7 disc about 70 times more.

| Element | What it is | Key parameters (`JointSpec`) |
|---|---|---|
| Tongue (`male_boss`) | square boss with one chamfered corner key (makes the joint one-way), dovetail slot in its top | `boss_size`, `boss_min_height`, `key_chamfer` |
| Recess (`female_cutter`) | matching pocket in the receiver, larger by 2 x `boss_clearance`, same slot in its floor | `boss_clearance` (per side, tune with a print) |
| Carrier (`carrier`) | separate printed part, same part on both sides of a joint; slides into the dovetail slot with friction; push-out hole through the stop wall | `carrier_l/w/t` (the envelope), `dovetail_deg`, `slot_clearance` |
| Pockets | glue pockets for rings (centre pin through the hole, annular glue-relief groove) or one disc pocket (cross grooves); magnets sit slightly proud | `pocket_web`, `magnet_proud`, `glue_groove_*`, per-magnet `diametral_clearance` |
| Polarity mark | `+` = glue N out, `-` = glue S out; make a `+` carrier and a `-` carrier so halves attract | `mark_size/depth` |
| Disc presets | `DISC_PRESETS`: 15x4, 20x5, 25x7, 30x4 (30x4 does NOT fit the default envelope) | add real magnets from `config/cad.yaml` via `presets_from_config` |

**Envelope rule.** `carrier_l x carrier_w x carrier_t` is fixed and sized from the largest disc that must ever fit (25x7: pocket 25.3 + 2 x 1.2 wall = 27.7 <= 28 wide; depth 6.95 + 1.2 floor = 8.15 <= 8.5 thick). Any carrier within the envelope fits every slot, so a stronger magnet later means reprinting one small carrier, not the sections.

**Frames.** Carrier frame: face centre at origin, +Z out of the face, slide along X. Joint frame: origin at the joint face centre, +Z along the boss (male) or into the receiver (female). Give each section a `RigidJoint` at its joint frame, one more for the carrier (`carrier_location_male/female`), and connect: the boss seats in the recess when the frames coincide.

```python
from joints import JointSpec, presets_from_config, geometry, carrier, male_boss, female_cutter
spec = JointSpec(presets=presets_from_config(cfg), preset="disc20x5")
g = geometry(spec)
receiver = receiver - joint_frame_a * female_cutter(spec, g)   # recess + slot, at the receiver's joint frame (a Location)
tongue_part = tongue_part + joint_frame_b * male_boss(spec, g)  # boss + slot, at the tongue section's joint frame
carrier_plus, carrier_minus = carrier(spec, mark="+"), carrier(spec, mark="-")
```
Tests (`tests/test_joints_sections.py`): carrier inside envelope, pocket walls >= `pocket_min_wall`, carrier does not overlap its slot, retention estimate labelled, magnet budget.

## Retention estimate and magnet budget

`estimate_retention(spec, variant, mass_g, lever_mm, accel_g, derating)` returns pull-off force, bending-moment capacity versus load, tongue bearing force and angular/tip play. It is an ESTIMATE: it substitutes the rated on-iron force for the magnet-to-magnet pull, derates it for the gap (`est_gap_derating`), and assumes the joint opens about the boss edge. A `moment_ratio` below 1 is normal for small rings; it means the tongue must carry the bending (check `tongue_bearing_force_N` and `angular_play_deg`, then deepen the tongue or add a dovetail if play is too large). Label results as estimates in docs.

`magnet_budget(spec, n_carriers, on_hand)` returns needed vs owned per preset; use it before fixing positions and stack height (for example 64 rings needed against 40 owned fails).

## Snap-lip retention (`sections.py`)

Pattern for holding a part in an open cradle without extra hardware: the open side is cut off along a lip line so the opening chord is `overhang` per side narrower than the part's widest chord. The part is pressed in from the open side, the two arms flex about 2 x overhang, the lip then holds it. A taper toward one end also wedges the part against motion that way.

- `lip_y(row, sign, clearance, overhang)`: lip plane position per station (bisection on the chord).
- `front_cutter(...)`: the solid that removes everything on the open side.
- Why it was chosen: works with any section, no extra parts, open front, one parameter. Limits: motion against the taper is held by lip and friction only; PLA arm flex of 0.5 mm over about 25 mm free length is far below the elastic limit (estimate). Strap slots are the fallback if the snap holds too weakly.
- Tune `overhang` (0.3-0.8 mm) and `clearance` with the fit-test coupon, not by reasoning.

## Lofted-section cavity (`sections.py`)

Each station row is `(z, cx, cy, a, b, theta_deg, n, bend)`: a tilted superellipse (`n` = 2 ellipse, larger = boxier) with a parabolic centre-line bend. `loft(rows, sign, grow)` builds the solid; the cavity is `grow = CLEARANCE`, the shell `grow = CLEARANCE + WALL`; `cradle_shell(rows, clearance, wall, overhang, sign)` combines loft, cavity and lip cut into an open snap-lip grip (add the mounting plate or joint boss yourself). `sign = -1` builds the other hand from the same rows.

Why not an ellipse: on a real handle a plain ellipse through the bounding extents interfered by hundreds of mm3 with gaps to -0.9 mm; the tilted bent superellipse gave 0 interference and gaps 0.2-0.6 mm.

## Fitting stations to measured geometry

```
python cad/sections.py measure --mesh ref.stl --z 28 34 40        # centre and half extents of the hull per z
python cad/sections.py fit --mesh ref_a.stl --mesh ref_b.stl --z 28 34 40 46 52 57
```
(with a runner configured: `compute.py run -- <same command>`, then `pull`) for the commands above.
`fit` fits each station to the convex hull of the union of the meshes' sections; the curve hugs the hull from outside (poking in is punished 5x). Paste the printed rows into `params.py` with a `[MODEL]` or `[MEASURED]` tag, note the residual range, and let `CLEARANCE` supply the air gap. Use the `--guess` option when the optimiser lands on the wrong tilt; supply a starting tilt `theta` close to the measured one.
