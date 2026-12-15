---
name: cad-modeling
description: Parametric modelling of physical 3D-printable components with a decided Python CAD toolchain (build123d/OpenCASCADE, trimesh + manifold3d checks, OCP CAD Viewer, headless Blender only for organic meshes) plus a bootstrap that adds the project skeleton, numeric fit checks, a joint library and a fit-test coupon. Use whenever the user wants to design, model, generate, modify or continue work on a physical component, part, enclosure, bracket, mount, holder, cradle, adapter, joint, magnet connector or multi-part assembly for 3D printing or CAD (STL, STEP, 3MF), in any project, even if they never say "CAD" - "make a holder for X", "design a case", "a mount that clips onto Y", "modify the cradle", "does this part fit the printer", "print a fit test". Do not use for 3D graphics, games, rendering-only or animation work, or for slicer/printer calibration questions. Heavy runs go through the compute runner (see section 5b).
argument-hint: "[project folder or part to design]"
---

# cad-modeling: parametric parts for 3D printing

The toolchain is already decided and built. Do not re-analyse it; reuse it. Re-evaluate the toolchain only if the user asks.

## 1. First moves

1. **Read the private profile** at `${CLAUDE_SKILL_DIR}/../private-cad-profile/profile.yaml` (printer, bed offset, tool paths, filament, magnets on hand). It holds this user's machine facts; they must never be copied into this skill. If it is missing, auto-detect tool paths (PATH, standard install folders) and ask the user for the printer name and build volume (offer to save them to a new profile there).
2. **Find the project.** Read its `CLAUDE.md` and `README.md` first: they override defaults here (folder layout, where absolute paths go, backup rules, doc updates).
3. **Skeleton present?** If `cad/params.py` and `config/cad.yaml` exist, continue the project. Otherwise bootstrap (idempotent, never overwrites):

```
<python> ${CLAUDE_SKILL_DIR}/scripts/bootstrap_cad_project.py <project dir> [--with joints,sections] [--dry-run]
```
   Needs PyYAML (use the project venv, or `uv run --with pyyaml python ...`). Create the venv first if needed (`uv venv .venv --python 3.12`, then `uv pip install -r requirements.txt`). Details: `references/bootstrap.md`.

## 2. The decided toolchain (rationale and rejected options: `references/toolchain.md`)

- **build123d (OpenCASCADE)** for every precise parametric part: Python, diffable, STEP out, RigidJoints for assemblies.
- **trimesh + manifold3d** for checks and mesh booleans. **Headless Blender** (`blender -b -P`) only for organic or cosmetic meshes.
- **OCP CAD Viewer** (`ocp_vscode` + VS Code extension `bernhard-42.ocp-cad-viewer`) for assemblies: part tree, transparency, clipping, live update. Steps in `references/toolchain.md`.
- CPU only; the GPU is not used. Verified versions are pinned in `requirements.txt`.

## 3. Workflow (full checklist: `references/workflow.md`)

1. **Requirements first.** Ask what is not already decided: layout or sections, joints, hardware on hand (check the profile; count magnets needed against owned), handedness, adjustability, material, serviceability (for example battery access). Record answers with `[USER]` tags.
2. **References.** Official specs, then manufacturer or WebXR models, then community scans. Record each licence, one folder per download, with a SOURCE.txt. Reference meshes are **fit-check-only, never printed geometry** (usually non-commercial licences). Cross-check at least two sources, flag disagreements, verify handedness from x-bounds, and hand the user a caliper checklist for what remains unverified.
3. **Sketch or open design decisions?** Before any 3D work, load `references/design-sketch-compare.md`: brief, 2D drawings, one comparison sheet per decision with a PRO (green) / CONS (red) table under the pictures, user picks, approval of the chosen combination.
4. **Build order:** surrounding objects first (section 4) -> `params.py` -> keep-outs -> parts -> joints and assembly -> numeric checks -> **print a fit-test coupon first** -> update docs and the plan.
5. Every number goes in `cad/params.py` with a source tag (`[MEASURED] [PUBLISHED] [MODEL] [USER] [ESTIMATE]`). No literals elsewhere.

## 4. Deliverable rules (user, mandatory)

1. **Surrounding objects first.** Before modelling any part, create or fetch every object the design must fit around or against (for example the controller a cradle holds, a hand zone, a mating part, a wall): download a model or scan, or build a measured proxy in `cad/reference.py`. Align it, check its handedness and dimensions, and place it in the project frame. No part geometry is drawn before these references exist; every fit check runs against them.
2. **One file per component.** Every single component (each printed part, each insert, each piece of hardware that is modelled, and each reference object) is exported as its own STEP file (plus STL/3MF for printed parts), named after the component, e.g. `outputs/<module>/parts/<component>.step`, so the user can open any one component alone in SolidWorks. The combined assembly STEP is exported in addition, never instead.
3. **One colour per component.** Every component has its own fixed, distinct colour (colours identify components only; they do not encode material, function or hand), defined once in `params.py` (for example a `PART_COLORS` dict) and applied to its shape in the assembly STEP and the OCP viewer. Reference objects (controller, scans) are grey and may be semi-transparent; no two components share a colour. A new component without a colour entry is an error: the build must fail or warn loudly. Write the colour on every face (XCAF ColorSurf, AP214), not only on the solid, or SolidWorks shows grey (see references/lessons.md). Export a deep copy of each component into the assembly: copies or mirrors that share geometry (bolt_1/bolt_2) otherwise collapse to one colour in the STEP writer.
4. **Print list format.** When the user asks for the parts to print, return: one line with the absolute folder path; a table `| File | Copies |` with one row per `.3mf`, sorted alphabetically by filename (spares as `2 (+1 spare)`); one line for non-printed items (springs, screws, magnets) with size and quantity. No extra columns or notes unless asked.

## 5. Verification rule

Claude never inspects images or pages for correctness (and never opens PNG or HTML files). Verification is numeric: `scripts/check_fit.py` (interference volume, min/max gap over the contact region, keep-out intersections, bed fit with offset, watertight, wall estimate, mass estimate) and `scripts/check_mesh.py`. The user looks at the result in the OCP viewer or the slicer. Hand over the path of the exported STL/3MF and say what to look at.

## 5b. Where heavy runs happen

If a compute runner is configured on this machine (a `private-compute-server` skill, or a compute guard hook that denies a command and prints a runner command), builds, numeric checks, tests and slicing go through it, not the local machine: build on the runner, `pull` the STEP, then view it locally with `python scripts/view_step.py <file.step>` (display only; it loads an already built STEP and builds nothing; it is the only modelling script the guard allows, and only while its content equals the template). Treat pulled results as the project's outputs only after one local comparison the first time. Stays local: editing, the 3D viewer, the GUI slicer, Blender, trivial one-offs (`python -c` without CAD imports, or one that only prints a library version). No runner configured = everything local, including `python cad/assembly.py` with the viewer. If the runner is unreachable, ask the user; never work around a denial and never lift the guard yourself.

## 6. Reusable pieces

| Need | Use |
|---|---|
| Load-carrying joint with magnets that only retain | `cad/joints.py` (tongue/recess, sliding magnet carrier, ring pockets, retention estimate, magnet budget) - `references/patterns.md` |
| Grip an irregular part (handle, bottle) | `cad/sections.py` (bent superellipse loft cavity, snap-lip retention, station fitting) - `references/patterns.md` |
| Place a scan against a model | `scripts/align_scan.py` (multi-start ICP; trust only low rms AND clear second-best ratio) |
| Test a clearance before the full print | `cad/fit_test.py <part> --reference <ref>` |
| Organic shell | `scripts/blender_shell_smoke.py` as template, then `scripts/mesh_boolean.py` to combine |

Add the optional libraries with `--with joints,sections` at bootstrap time (or re-run the bootstrap later; it only adds what is missing).

## 7. Rules that prevent known failures (more in `references/lessons.md`)

- Export STL/3MF with `Mesher` (`common.export_part`), never `export_stl` (not watertight). trimesh needs `lxml` for 3MF.
- A downloaded "right" model can be left-handed: check x-bounds against the other hand before use.
- PLA clearances (about 0.2 mm diametral press/glue, 0.35 mm per side snug handheld, 0.2-0.6 mm gap target) are starting points to validate with a coupon.
- Small ring magnets are about 70x weaker than a 25x7 disc: geometry carries the load, magnets only retain.
- Mark every value measured or estimate; never write an estimate into a log as fact.
- Web downloads go through Brave (the global browser rule); login-gated sites (for example MakerWorld) are skipped and reported to the user, not worked around.
- Never open HTML or PNG files yourself; give the user the absolute path.
- Do not commit unless asked. Never put machine paths, usernames, emails or the user's printer into this skill folder: they live in `private-cad-profile/` and in the project's `config/cad.yaml`.
