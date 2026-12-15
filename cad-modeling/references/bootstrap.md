# Bootstrap script reference

`scripts/bootstrap_cad_project.py TARGET [--profile FILE] [--with joints,sections] [--no-docs] [--dry-run]`

Run it with the project venv python (needs PyYAML). It adds the CAD skeleton to a project folder.

## What it adds

| Path in the project | Contents |
|---|---|
| `cad/params.py` | single source of truth; source tags `[MEASURED] [PUBLISHED] [MODEL] [USER] [ESTIMATE]`; hand switch `HAND`/`sx()`; clearance block; keep-outs; fit-check settings |
| `cad/common.py` | paths, config, `usable_bed`, `fits_bed`, `shape_to_mesh`, `export_part` (STEP + Mesher STL/3MF), `orient_for_print` |
| `cad/holder.py` | SAMPLE part (replace); shows the module conventions and a RigidJoint |
| `cad/reference.py` | reference meshes in one documented frame, fit-check-only; mirror and alignment handling |
| `cad/keepouts.py` | hard/soft keep-out solids with `enabled` switches |
| `cad/assembly.py` | named coloured parts, RigidJoints, `show()` guarded when no viewer runs, STEP + STL/3MF export to `outputs/parts/`, `--no-show`, `--no-export` |
| `cad/fit_test.py` | slices a coupon from any part at a chosen or tightest height |
| `scripts/check_mesh.py` | bbox vs usable bed, watertight, volume, wall estimate, mass estimate, interference against other meshes |
| `scripts/check_fit.py` | part vs reference interference and gap stats, keep-out matrix, joint frames, per-part mesh checks |
| `scripts/align_scan.py` | multi-start ICP; reports rms, second-best ratio, `reliable` verdict |
| `scripts/view_step.py` | display-only viewer: shows an already built STEP in the OCP viewer, builds nothing (the compute guard allows exactly this content) |
| `scripts/mesh_boolean.py`, `smoke_chain.py`, `blender_shell_smoke.py` | boolean union/difference check; whole-chain smoke; Blender template |
| `tests/test_smoke.py` | params sane, parts valid, headless assembly, watertight export, fit checks pass |
| `cad/joints.py`, `cad/sections.py`, `tests/test_joints_sections.py` | only with `--with joints,sections` |
| `config/cad.yaml` | printer, bed offset, tools, filament, check limits, magnets on hand, seeded from the private profile |
| `requirements.txt` | pinned versions; for an existing file only missing packages are appended |
| `.gitignore`, `README.md`, `CLAUDE.md` | a managed block each (created if the file is missing) |

## Guarantees

- **Idempotent.** A second run prints `no changes`. Managed blocks are found by marker; identical files are skipped.
- **Never overwrites.** A file that exists with different content is left alone and listed under "left unchanged".
- **Backups.** Before editing a file git does not track, it copies it byte for byte to `<file>.bak-YYYY-MM-DD` (same-day repeats get `b`, `c`, ...) and compares the copy before editing. Tracked files are not copied (git has them). Backups are real copies, never rebuilt from memory.
- **Host conventions.** Machine paths only in `config/cad.yaml`; generated files only in `outputs/` (git-ignored); README and CLAUDE updated. If the parent folder has a `README.md` with a "Layout of a project" section and a `CLAUDE.md` (the multi-project convention), the `docs/development/{brainstorms,plans/...}` skeleton is created too. Read the host's `CLAUDE.md` for anything more (new-project checklist, folder icon, index rows) and do those by hand.

## Profile and config seeding

Profile lookup: `--profile`, then `$CAD_PROFILE`, then `private-cad-profile/profile.yaml` next to the skills. Used keys: `tools.blender_exe`, `tools.slicer_exe`, `printer.*` (`build_volume_mm`, `bed_offset_mm`, `nozzle_mm`, ...), `filament.*`, `check.min_wall_mm`, `magnets_on_hand`. Without a profile: tools are auto-detected (PATH, standard install folders); printer values are asked on a terminal, else left `null` and reported as `NEEDS INPUT` (the bed check is then skipped and says so). `config/cad.yaml` is created once and never rewritten.

## After bootstrapping

1. Create the venv and install requirements.
2. Edit `params.py` frame notes and values; replace `holder.py` and the `component` reference with the real design.
3. `python cad/assembly.py --no-show`, `python scripts/check_fit.py`, `python -m pytest -q` must pass. (with a runner configured: `compute.py run -- <same command>`, then `pull`)
4. Update README/CLAUDE (commands, hard limits, decisions) in the same session.
