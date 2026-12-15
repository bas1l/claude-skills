# Lessons and gotchas

Each item cost time once. Read before debugging a check or choosing a clearance.

## Contents
- Export and file formats
- Meshes and checks
- References and scans
- Fit and printing
- Magnets
- Environment

## Export and file formats

- **build123d `export_stl` produced non-watertight output** (9 unwelded face groups on a trivial filleted block). Use `Mesher` (`common.export_part`): it shares vertices across B-rep faces and also writes 3MF.
- **trimesh needs `lxml` to read 3MF.** Without it a 3MF check fails with an import error; it is pinned in `requirements.txt`.
- **`trimesh.Trimesh(..., process=True)` on a manifold3d result can break watertightness** (vertex merging re-welds points that manifold kept apart). Build result meshes with `process=False`.
- Use `Mesher` deflection 0.01 mm / angular 0.1 for exports; coarser values make wall and interference numbers noisier.

## Meshes and checks

- **The ray-cast wall estimate has an edge-guard effect at knife edges.** The check skips samples within 1 mm of a sharp edge, because there an inward ray grazes the neighbouring face and reports about 0. A genuinely thin knife edge is also hidden by the guard: inspect such features by section. The number is an estimate, never a proof.
- Interference volumes below a few mm3 are mesh noise; `INTERFERENCE_TOL_MM3` sets the tolerance.
- Signed gaps need a CLOSED stand-in for the reference. Scans may be open: use the mesh if watertight, else its convex hull, and only where the real surface is convex.
- A check that cannot fail is not a check: move a part into a keep-out once and watch the check fail.
- Mass and print time are estimates from volume (solid fraction x density, flow rate). They are good to about +/-30 %; the slicer gives the real numbers.
- **Account for the bed offset.** Some printers have a dead margin on the min side (printable X starts at 5 mm, say). Usable volume = build volume minus offset; `common.usable_bed` does this. Sorted-extent comparison (`fits_bed`) checks whether any axis-aligned orientation fits.

## References and scans

- **Downloaded "right" models can be left-handed.** Compare the x-bounds with the other hand's model (one hand's model spans, say, -30..+37.8 mm in x, the other hand the mirror). A folder labelled "right" once held left-handed geometry and its "left" twin was a byte-identical copy. Mirror in `reference.py`, once, and document it.
- **Scan alignment: trust it only with a low rms and a clear second-best ratio.** `align_scan.py` reports both. A good result looked like rms 0.26 mm with the second-best start 4.7x worse; a ratio near 1 means an ambiguous pose. Otherwise fall back to section measurements: slice both meshes at known heights and compare outlines.
- Scans can disagree with published specs (62-63 mm measured vs 67 mm published for a head width). Record the disagreement, design to the safer value, put it on the caliper checklist.
- Low-poly render assets (WebXR models and the like) are good to about +/-2 mm. Use a scan or caliper for clearance-critical surfaces.
- Reference meshes are fit-check-only; they often carry NC licences. Never embed their geometry in printed parts; model from your own measured numbers.
- **Wrap manifold3d results with `trimesh.Trimesh(..., process=False)`.** `process=True` re-merged vertices and gave a non-watertight mesh from a valid manifold boolean result.
- **A plain ellipse cavity interfered where a tilted superellipse did not** (233-335 mm3 interference and gaps down to -0.9 mm, against 0 and +0.2..0.6 mm). Model irregular grips with `sections.py`.

## Fit and printing

- **PLA clearances are starting points, validated with coupons:** about 0.2 mm diametral for press or glue pockets, 0.35 mm per side for a snug handheld cradle, a 0.2-0.6 mm gap target over the gripped region, 0.12 mm per side for a sliding dovetail (friction), 0.2 mm per side for a tongue in a recess. Re-tune per printer and filament.
- Minimum wall: about 1.2 mm (3 perimeters at a 0.4 mm nozzle); design walls 2.5-3 mm.
- Snap lips: arms flex about 2 x overhang; try 0.3-0.8 mm overhang in the coupon. Retention in the direction against the taper relies on the lip and friction only.
- Print orientation changes strength and supports: put the lips or the largest flat face on the bed, joint tongues up, and avoid supports in functional cavities.

## Magnets

- **Small ring magnets are about 70x weaker than a 25x7 disc** (a few newtons against about 294 N as claimed on a model page). Geometry (tongue and recess, dovetails) must carry the load; magnets only retain. Retention estimates are labelled estimates until pulled on a real print.
- **Count magnets needed against magnets owned** before fixing a layout (carriers x positions x stack per joint x joints). The profile lists what the user has.
- Polarity: engrave a mark on each carrier ('+' = glue N out) and glue with a test magnet to confirm; both halves of a joint must attract.
- Glue pockets need a relief groove and a centre pin for rings so the magnet seats flat and slightly proud.

## Environment

- **Keep the user's PC usable.** Run builds and checks at idle priority (`cmd /c start /low /b /wait <python> <script>`). Set `OMP_NUM_THREADS=2` (plus the MKL/OpenBLAS/NumExpr equivalents). Decimate reference scans to 5k faces or fewer before booleans. Use coarse Mesher tolerances for checks and fine ones only for the final export. Run only one heavy job at a time. An uncapped concept build once reached 8.9 GB RAM and 63 threads.
- **CPU-only kernels.** OpenCASCADE, trimesh and manifold3d use the CPU; the GPU is not used or needed.
- Lofts and boolean matrices are slow (minutes); run them as background jobs and keep a `--quick` path for iteration. ICP with many starts is also slow (minutes): lower sample counts for a first look.
- Use the project venv; run scripts that read downloaded files with `python -I`.

## Coloured STEP for SolidWorks (2026-11-29, fix confirmed by the user in SolidWorks 2021)
- build123d `export_step` puts the colour on the solid (and on assembly instances as `OVER_RIDING_STYLED_ITEM`); SolidWorks 2021 then shows those parts grey.
- Write an XCAF document and set `XCAFDoc_ColorSurf` on EVERY FACE, AP214 schema (SolidWorks reads body/face colours from AP214, not AP203: https://help.solidworks.com/2017/English/SolidWorks/sldworks/c_Step_Files.htm). Skip the solid-level colour: combined with face colours OCC writes override chains.
- Bake each part's location into its geometry before adding it, or XCAF leaves its faces uncoloured.
- Verify by parsing the STEP: every `ADVANCED_FACE` must be the target of a `STYLED_ITEM` with the expected `COLOUR_RGB`; count distinct colours = component count.
- Mirrored or copied parts share geometry and collapse to one colour: export a deep copy of each.
- Reference helper: titanfall2-vr-gunstock `cad/linkage/step_color.py` (`write_step(path, [(name, shape, rgba)], assembly_name=None)`).
