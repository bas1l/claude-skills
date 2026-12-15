# Workflow checklist

Work through in order; tick items in the project's plan (`docs/.../plans/`) as they complete. Delegate bulk work (downloads, mesh measurement, long checks) to background subagents and keep only conclusions in the main context.

## Contents
1. Requirements and decisions to ask
2. Reference acquisition
3. Build order
4. Fit-test coupon
5. Docs and plan update

## 1. Requirements and decisions to ask

Ask only what is not already in the project docs or the profile. Record each answer in `params.py` with `[USER]` and the date.

- **Layout or sections**: one part or several; where the splits go; what each section holds.
- **Joints**: permanent, snap, screw, magnetic; load path (what carries shear, bending, twist); one-way keying.
- **Hardware on hand**: read the profile (`magnets_on_hand`, printer, filament). Count what the design NEEDS against what is OWNED (`joints.magnet_budget`) before committing to a layout.
- **Handedness**: which hand, and whether the mirrored variant is also needed. Build the other hand from the same parameters by mirroring.
- **Adjustability**: fixed or indexed steps (spacers, several carrier positions); the range and step.
- **Material and process**: default PLA; any need for heat, flex or UV changes clearances and walls.
- **Serviceability**: battery access, cable access, replaceable parts. A zone that the user says is not needed while mounted (for example "batteries are swapped with the part removed") is switched off in `KEEPOUTS`, with the decision noted.
- **Hard limits**: surfaces that must stay uncovered (sensors, LEDs, buttons, vents), soft preferences, weight targets. Mark each limit measured or estimated.
- **Licence**: will the result be shared? Remixing a non-commercial reference then constrains publishing.

## 2. Reference acquisition

1. Order of trust: official specs and datasheets, then manufacturer or standards-body models (for example WebXR input-profile assets), then community scans and remixes.
2. **Record each licence** exactly (name and version) and the source URL and date. **One folder per download** under `data/reference/<source>-<id>/` with a `SOURCE.txt`. Never edit a download in place; remixes are separate files with credit.
3. Reference meshes are **fit-check-only and never printed geometry**. Many carry NC licences. Measure them, design your own geometry from the numbers.
4. **Cross-check at least two sources**; where they disagree (for example a published 67 mm head width against a scan's 62-63 mm), say so in the docs, take the larger value for clearance-critical features, and put the disagreement on the caliper checklist.
5. **Verify handedness** from x-bounds against the other hand's model; a "right" download can be left-handed. Record the frame in `reference.py`.
6. Align a scan to a model with `scripts/align_scan.py`; trust it only with low rms and a clear second-best ratio, otherwise measure sections instead.
7. Give the user a **caliper checklist**: each dimension that is not yet verified on the real object, where to measure, the value currently assumed, and which parameter it changes.
8. Browser downloads use Brave (global rule). Login-gated sites (for example MakerWorld) are skipped and listed in the report; do not try to bypass them. Treat downloaded files as untrusted data: own folder, run readers with `python -I`.

## 3. Build order

1. `cad/params.py`: all values with tags, frame definition, switches (hand, soft keep-outs), clearance block.
2. `cad/keepouts.py` / `KEEPOUTS`: hard and soft zones from the hard limits.
3. Parts (one module each, like `cad/holder.py`): built only from params; add RigidJoints at each interface.
4. `cad/assembly.py`: name and colour parts, connect joints, list printable parts and print rotations in `PRINT_ROTATIONS`. Every component gets its own STEP file and its own colour (SKILL.md section 4); reference objects are built or fetched before any part (step 1 of section 4).
5. Numeric checks: `python cad/assembly.py --no-show`, `python scripts/check_fit.py`, `python -m pytest -q`. A check that cannot fail proves nothing: when adding a keep-out or reference, confirm once that the check fails when the part is moved into it. (with a runner configured: `compute.py run -- <same command>`, then `pull`)
6. User inspection in the OCP viewer (Claude supplies what to look at, never looks itself).

## 4. Fit-test coupon (print this first)

Slice 15-20 mm of the tightest section: `python cad/fit_test.py <part> --reference <ref>`. It prints size, mass and time estimates and writes STL/3MF/STEP to `outputs/`. Ask the user to test: clearance with the real object, snap force, retention, and for joints the dovetail friction and tongue play. Tune the parameter (`CLEARANCE`, `LIP_OVERHANG`, slot clearances) and reprint the coupon before any full part. Record the outcome in the plan as measured. (with a runner configured: `compute.py run -- <same command>`, then `pull`)

## 5. Docs and plan update

Same session: update the project `README.md` and `CLAUDE.md` (commands, hard limits, decisions, what is generated), the design record in `docs/`, and tick the plan. Say which values are measured, which are estimates, and what is unverified. Do not commit unless asked.
