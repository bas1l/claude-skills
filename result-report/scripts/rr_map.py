"""The `pipeline_map:` key of a content file: a pipeline-map drill-down map as the visual of the pipeline unit.

result-report reuses pipeline-map's scripts by path (never copies them); this module is the only place that knows both.

    pipeline_map:
      file: path/to/pipeline.json     # required, relative to the content file (or absolute): a schema-2 pipeline-map file
      repo: .                         # optional: the folder the map's sources are relative to (default meta.project_root)
      level: <node id>                # optional, passive outputs only: the level drawn as the video/slides figure (default: the root)
      highlight: [<node ids>]         # optional: the steps the report is about (dashed ring on every level that holds them)

load() validates the map with pipeline-map's validator (every cited line and number), lays out every level through
uml_build (its geometry checks fail the build) and returns what the renderers need:
  page   -> embed_page(): the map as a self-contained page for an iframe (srcdoc) of the report page
  video / slides -> info["spec"]: the chosen level as a `diagram:` spec that rr_uml_mpl.py draws
"""
import html
import importlib.util
import json
import sys
from pathlib import Path

PM_SCRIPTS = (Path(__file__).resolve().parent.parent.parent / "pipeline-map" / "scripts").resolve()
MAP_ID = "pm1"
KEYS = ("file", "repo", "level", "highlight")


def pm_path():
    """Make pipeline-map's scripts importable (appended: result-report's own modules keep priority). Raises if missing."""
    if not (PM_SCRIPTS / "export_uml_spec.py").is_file():
        raise FileNotFoundError(f"pipeline-map scripts not found at {PM_SCRIPTS}: `pipeline_map:` needs the pipeline-map skill next to result-report")
    if str(PM_SCRIPTS) not in sys.path:
        sys.path.append(str(PM_SCRIPTS))


def pm_build_page():
    """pipeline-map's build_page.py under another module name (result-report has its own build_page.py)."""
    pm_path()
    if "pm_build_page" in sys.modules:
        return sys.modules["pm_build_page"]
    spec = importlib.util.spec_from_file_location("pm_build_page", PM_SCRIPTS / "build_page.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pm_build_page"] = mod
    spec.loader.exec_module(mod)
    return mod


def ring_of(nodes, root, highlight):
    """Highlighted steps plus every parent that contains one (the same rule the embedded page uses)."""
    return pm_build_page().ring_ids(nodes, root, highlight)


def load(cfg, content_dir, project_root):
    """Validate the `pipeline_map:` entry and return dict(path, data, nodes, root, level, highlight, repo, spec, warnings)."""
    if not isinstance(cfg, dict):
        raise ValueError("pipeline_map: must be a mapping with `file:` (see core/content-model.md)")
    extra = set(cfg) - set(KEYS)
    if extra:
        raise ValueError(f"pipeline_map: unknown key(s) {sorted(extra)}; allowed: {list(KEYS)}")
    if not cfg.get("file"):
        raise ValueError("pipeline_map.file: required (path to a pipeline-map pipeline.json)")
    path = (Path(content_dir) / str(cfg["file"])).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"pipeline_map.file does not exist: {path}")
    repo = (Path(content_dir) / str(cfg["repo"])).resolve() if cfg.get("repo") else Path(project_root)
    if not repo.is_dir():
        raise FileNotFoundError(f"pipeline_map.repo does not exist: {repo}")
    pm_path()
    import export_uml_spec
    import validate_pipeline
    from pm_common import STRUCTURAL_KINDS
    try:
        data = json.loads(path.read_text(encoding="utf8"))
    except ValueError as e:
        raise ValueError(f"pipeline_map.file {path} is not valid JSON: {e}") from e
    if data.get("meta", {}).get("schema") != 2:
        raise ValueError(f"pipeline_map.file {path} is not a schema-2 pipeline.json (build it with pipeline-map's make_pipeline.py)")
    ctx = validate_pipeline.validate(data, repo)
    if ctx.errs:
        raise ValueError(f"pipeline_map: the map fails pipeline-map's validator ({len(ctx.errs)} errors; run validate_pipeline.py on it):\n  "
                         + "\n  ".join(ctx.errs[:15]))
    nodes, root = data["nodes"], data["root"]
    level = cfg.get("level") or root
    if level not in nodes or not nodes[level].get("children"):
        raise ValueError(f"pipeline_map.level {level!r} is not a parent node of the map")
    hl = cfg.get("highlight") or []
    if not isinstance(hl, list):
        raise ValueError("pipeline_map.highlight must be a list of node ids")
    ring = ring_of(nodes, root, hl)  # raises on an unknown, root or structural id
    # passive spec: the chosen level, with the ring on its children that are or contain a highlighted step
    spec = export_uml_spec.export(nodes, level)["diagram"]
    here = [k for k in nodes[level]["children"] if k in ring and k in spec["boxes"]]
    if hl and not here:
        raise ValueError(f"pipeline_map.highlight {hl} is not inside level {level!r}: choose a level that holds it, or drop level")
    if here:
        spec["highlight"] = here
    # every level is laid out now, so a layout problem stops rr_content.py instead of the page build
    from rr_lang import labels
    import layout_uml
    for k, n in nodes.items():
        if n.get("children"):
            layout_uml.build_level(k, nodes, "c", labels("en"))
    return dict(path=path, data=data, nodes=nodes, root=root, level=level, highlight=hl, repo=repo, spec=spec, warnings=list(ctx.warns),
                structural=STRUCTURAL_KINDS)


def alt_text(info):
    nodes, root = info["nodes"], info["root"]
    n_levels = sum(1 for n in nodes.values() if n.get("children"))
    top = ", ".join(nodes[c]["title"] for c in nodes[root]["children"] if nodes[c]["kind"] not in info["structural"])
    return f"Drill-down pipeline map, {n_levels} levels: {nodes[root]['title']}. Top level: {top}."


def embed_page(info):
    """-> the self-contained map page (html text) for the iframe; the inner page must not load anything from the network."""
    page, _ = pm_build_page().build(info["data"], embed={"id": MAP_ID, "highlight": info["highlight"]})
    import re
    for ext in re.findall(r'(?:src|href)="(https?:[^"]+)"', page):
        raise ValueError(f"external resource not allowed in the map page (the report must work offline): {ext}")
    return page


def iframe_html(info, lab):
    """The pipeline unit's visual: the map in an iframe (srcdoc), sized by the map through postMessage."""
    srcdoc = html.escape(embed_page(info), quote=True)
    return (f'<iframe class="pipemap" id="pipemap" data-map-id="{MAP_ID}" data-root="{html.escape(info["root"], quote=True)}" '
            f'title="{html.escape(alt_text(info), quote=True)}" style="height:640px" srcdoc="{srcdoc}"></iframe>')
