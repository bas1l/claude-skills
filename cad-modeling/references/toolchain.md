# Toolchain decision and viewer usage

Decided 2026-11-28 after a toolchain analysis; verified end to end the same day (Python 3.12, build123d 0.13.0, trimesh 5.2.2, manifold3d 3.5.5, numpy 2.5.5, ocp-vscode 4.3.0, Blender 4.5.1). Do not repeat the analysis. Re-evaluate only when the user asks, or when a project needs something below that the chosen tools cannot do (drawings, sheet metal, FEA).

## Contents
- Chosen tools and why
- Rejected alternatives
- Environment setup
- OCP CAD Viewer: steps
- Blender, slicer

## Chosen tools and why

| Role | Tool | Why |
|---|---|---|
| Precise parametric parts, STEP | **build123d** (OpenCASCADE kernel, Python) | scriptable, diffable, headless, B-rep fillets/booleans, `RigidJoint` assemblies, exports STEP |
| Mesh checks and mesh booleans | **trimesh + manifold3d** | watertight, ray-cast wall, sections, ICP support; manifold gives robust mesh booleans |
| Assembly inspection | **OCP CAD Viewer** (`ocp_vscode` + VS Code extension) | part tree, per-part transparency, clipping planes, live update on re-run, no GUI state to save |
| Organic or cosmetic shapes only | **headless Blender** (`blender -b -P script.py -- args`) | subdivision and sculpt-like shaping that B-rep kernels do badly |
| Slicing | the slicer named in the profile | not scripted unless asked |

Everything runs on CPU from one venv; the GPU is not used. Blender is a separate executable (path from the profile / `config/cad.yaml`).

## Rejected alternatives (one line each)

These reasons come from the decision session; they were judged, not benchmarked.

| Option | Reason it lost |
|---|---|
| OpenSCAD | CSG only: no STEP/B-rep, no fillets worth the name, weak assembly model, its own language instead of Python |
| FreeCAD MCP | Depends on a running GUI session and a bridge; document files are binary and not diffable; scripting is lower level than build123d |
| SolidWorks COM MCP | Windows and licence bound, COM automation is not headless or diffable. Deferred, not dead: revisit if drawings or formal assemblies are required |
| Zoo text-to-CAD | Cloud service, non-deterministic, does not tie into the project's own parameter table |
| Fusion MCP | Cloud account and licence, GUI bound, not diffable |

## Environment setup

```
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r requirements.txt     # pinned copy ships with the skeleton
```
Use the venv's python for every script. When a script reads files from a download folder, run it with `-I` (isolated mode) so a planted module cannot be imported; the skeleton's scripts insert their own `cad/` and `scripts/` folders explicitly, so `-I` works.

`requirements.txt` includes `lxml` (needed by trimesh to read 3MF), `lib3mf` (Mesher 3MF export), `fast-simplification` (decimation for display), `ocp-vscode`, `pytest`, `pyyaml`.

## OCP CAD Viewer: steps

1. Install once: `code --install-extension bernhard-42.ocp-cad-viewer`. The Python side (`ocp-vscode`) is in the venv. Undo: `code --uninstall-extension bernhard-42.ocp-cad-viewer`.
2. In VS Code, open the project folder and select the project venv as the Python interpreter.
3. Click the **OCP CAD Viewer** icon in the activity bar and start the viewer (it opens a panel and a local port).
4. Build and check first: `python cad/assembly.py --no-show` (with a runner configured: `compute.py run -- <same command>`, then `pull`). Then show the STEP in the viewer: `python scripts/view_step.py <file.step>` (display only; it loads an already built STEP, builds nothing, and is the one viewer script the compute guard allows). Without a runner, `python cad/assembly.py` (without `--no-show`) from the VS Code terminal builds and shows in one go: it calls `find_and_set_port()` and `show(...)`; the assembly appears with every part named and coloured.
5. Use the viewer: the **tree** on the left toggles each part's visibility; sliders set transparency (make references and keep-outs semi-transparent to judge fit); the clipping tab slices along an axis; re-running the script updates the view live.
6. With the viewer closed the script prints one `[viewer not running]` line and still exports. `--no-show` skips the viewer entirely (tests, CI).

Claude does not look at the viewer. It tells the user what to check there (which clip plane, which part pair).

## Blender, slicer

- Blender: `<blender_exe> -b -P scripts/blender_shell_smoke.py -- <out.stl>`; 1 Blender unit = 1 mm; export with the STL exporter; then run `check_mesh.py` and combine with `mesh_boolean.py`.
- Slicer: used by the user for the real print and time/filament numbers. Time and mass printed by this skeleton are estimates from volume, not sliced results.
