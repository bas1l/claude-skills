"""Visual-first layer shared by every renderer: budgets, the registry of visuals, rendering to PNG, coverage.

A report is VISUAL-FIRST: every unit (premise, question, pipeline, stage, result, conjecture) has a visual as its main
element; text is a caption of at most MAX_CAPTION characters; detail goes to click panels / speaker notes / narration.

Visual specs live in the content file under `visuals:` and are one of
    chart:  {type: scatter|line|bar|hist, stage, x, y?, x_label?, y_label?}       drawn from stage data (rr_figures)
    loader: {file, function, args?}                                               project code returning a matplotlib
                                                                                  Figure, or the path (str/Path) of a PNG or SVG file
and always carry `alt` (what the picture shows, in words, at most MAX_ALT characters; goes into the text dump and
screen readers), `real` (true: project data, false: made up) and `origin` (where the drawn numbers come from).
The reserved id "@diagram" is the content's UML `diagram:` (or, for a `pipeline_map:`, its chosen level exported as a diagram spec) rendered with matplotlib (rr_uml_mpl).

Fail-fast: a loader that returns anything else, a figure that is too small, a text label overlapping another or lying
outside the figure, a PNG that cannot be read: all raise.
"""
import importlib.util
import io
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.text import Text

# ---- default budgets (fail, never warn). Shorten the text; do not raise the limit to pass.
MAX_CAPTION = 200          # characters of the on-screen caption of one unit (page, slide, video frame)
MAX_TITLE = 90             # characters of a unit heading
MAX_ALT = 300              # characters of the alt text of a visual
MAX_FRAME_TEXT = 300       # characters of ALL on-screen text of one video frame (heading + caption + tags)
MAX_SLIDE_WORDS = 40       # words of the body of one slide (caption + tags), title not counted
MAX_BULLET = 120           # characters of one slide bullet (a caption is split into its sentences)
MIN_IMAGE_PX = 900         # width in pixels of a rendered visual
MIN_VIDEO_IMAGE_FRAC = 0.30  # share of a video frame the visual must cover
RESERVED_DIAGRAM = "@diagram"
VISUAL_KEYS = ("alt", "real", "origin")
DPI = 150


class VisualError(ValueError):
    pass


def validate_specs(visuals, stage_ids, has_diagram):
    """Structure of the `visuals:` registry (called by Content.validate_structure)."""
    if not isinstance(visuals, dict) or not visuals:
        raise VisualError("content: required field 'visuals' missing or empty (a visual-first report has at least one)")
    for vid, v in visuals.items():
        if vid == RESERVED_DIAGRAM or str(vid).startswith("@"):
            raise VisualError(f"visual id {vid!r}: ids starting with '@' are reserved")
        for k in VISUAL_KEYS:
            if k not in v or v[k] in (None, ""):
                raise VisualError(f"visual {vid}: required field {k!r} missing")
        if not isinstance(v["real"], bool):
            raise VisualError(f"visual {vid}.real must be true or false")
        has_chart, has_loader = "chart" in v, "loader" in v
        if has_chart == has_loader:
            raise VisualError(f"visual {vid}: give exactly one of 'chart' or 'loader'")
        if has_chart:
            ch = v["chart"]
            for k in ("type", "stage", "x"):
                if k not in ch:
                    raise VisualError(f"visual {vid}.chart: required field {k!r} missing")
            if ch["stage"] not in stage_ids:
                raise VisualError(f"visual {vid}.chart.stage {ch['stage']!r} unknown")
            if ch["type"] not in ("scatter", "line", "bar", "hist"):
                raise VisualError(f"visual {vid}.chart.type {ch['type']!r} not scatter/line/bar/hist")
            if ch["type"] != "hist" and "y" not in ch:
                raise VisualError(f"visual {vid}.chart needs y")
        else:
            for k in ("file", "function"):
                if k not in v["loader"]:
                    raise VisualError(f"visual {vid}.loader: required field {k!r} missing")


def unit_visuals(c):
    """[(unit kind, unit id, visual id)] for every unit that must have a visual. `c` is a raw or localised content dict.
    The title beat is exempt (a title frame or slide shows no data). Raises on a missing visual."""
    out = []
    for cat in ("definitions", "fixed_decisions", "derived"):
        for it in c["premises"][cat]:
            out.append(("premise", it["id"], it.get("visual")))
    out.append(("question", "question", c["question"].get("visual")))
    pl = c["pipeline"]
    out.append(("pipeline", "pipeline", pl.get("visual", RESERVED_DIAGRAM if (c.get("diagram") or c.get("pipeline_map")) else None)))
    for s in c["stages"]:
        out.append(("stage", s["id"], s.get("visual")))
    for r in c["results"]:
        out.append(("result", r["id"], r.get("visual")))
    for k in c.get("conjectures", []):
        out.append(("conjecture", k["id"], k.get("visual")))
    for kind, uid, vid in out:
        if not vid:
            raise VisualError(f"{kind} {uid}: no visual. Every unit needs a visual as its main element (field 'visual': an id from `visuals:`); text alone is not a report")
        if vid != RESERVED_DIAGRAM and vid not in c["visuals"]:
            raise VisualError(f"{kind} {uid}: visual {vid!r} is not defined under `visuals:`")
    return out


def coverage(c):
    """(units with a visual, total units). unit_visuals raises on a missing visual, so a returned pair is always n of n."""
    n = len(unit_visuals(c))
    return n, n


def caption_fields(c):
    """[(where, text)] of every on-screen caption, in a localised content dict."""
    for cat in ("definitions", "fixed_decisions", "derived"):
        for it in c["premises"][cat]:
            yield f"premise {it['id']}.caption", it["caption"]
    yield "question.caption", c["question"]["caption"]
    yield "pipeline.caption", c["pipeline"]["caption"]
    for s in c["stages"]:
        yield f"stage {s['id']}.caption", s["caption"]
    for r in c["results"]:
        yield f"result {r['id']}.claim", r["claim"]
    for k in c.get("conjectures", []):
        yield f"conjecture {k['id']}.text", k["text"]


def check_budgets(c):
    """Text budgets on a localised content dict (tokens resolved). Raises listing every violation."""
    bad = []
    for where, t in caption_fields(c):
        if len(t) > MAX_CAPTION:
            bad.append(f"{where}: {len(t)} characters, the caption budget is {MAX_CAPTION}. Shorten it, or move detail to `text` / `say` / `purpose`: {t[:70]!r}...")
    for vid, v in c["visuals"].items():
        if len(v["alt"]) > MAX_ALT:
            bad.append(f"visual {vid}.alt: {len(v['alt'])} characters, the budget is {MAX_ALT}")
    heads = [("meta.title", c["meta"]["title"])]
    for cat in ("definitions", "fixed_decisions", "derived"):
        for it in c["premises"][cat]:
            if it.get("term"):
                heads.append((f"premise {it['id']}.term", it["term"]))
    heads += [(f"stage {s['id']}.title", s["title"]) for s in c["stages"]]
    for where, t in heads:
        if len(t) > MAX_TITLE:
            bad.append(f"{where}: {len(t)} characters, the heading budget is {MAX_TITLE}")
    if bad:
        raise VisualError("text budget exceeded (visual-first: text is a caption):\n  " + "\n  ".join(bad))


# ------------------------------------------------------------------ rendering
def isect(a, b, tol=1.0):
    return min(a.x1, b.x1) - max(a.x0, b.x0) > tol and min(a.y1, b.y1) - max(a.y0, b.y0) > tol


def figure_flags(fig, edge=0):
    """Computed layout check of a matplotlib Figure: text/text overlap and text outside the figure."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    if not isinstance(fig.canvas, FigureCanvasAgg):
        FigureCanvasAgg(fig)
    fig.canvas.draw()
    W, H = fig.canvas.get_width_height()
    axes = [a for a in fig.axes if a.axison]
    skip = set()
    for ax in axes:
        for axis, vl in ((ax.xaxis, ax.get_xlim()), (ax.yaxis, ax.get_ylim())):
            lo, hi = min(vl), max(vl)
            eps = 1e-9 * (hi - lo)
            axis.get_majorticklabels()
            for tick, loc in zip(axis.get_major_ticks(), axis.get_majorticklocs()):
                if not (lo - eps <= loc <= hi + eps):
                    skip.add(id(tick.label1))
                    skip.add(id(tick.label2))
    items = []
    for t in fig.findobj(Text):
        if id(t) in skip or not t.get_visible() or not t.get_text().strip():
            continue
        bb = Text.get_window_extent(t)
        if bb.width < 1 or bb.height < 1:
            continue
        bp = t.get_bbox_patch()
        if bp is not None:
            bb = matplotlib.transforms.Bbox.union([bb, bp.get_window_extent()])
        items.append((bb, "text[" + t.get_text().replace(chr(10), " / ")[:40] + "]"))
    flags = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if isect(items[i][0], items[j][0]):
                flags.append(f"text overlap: {items[i][1]}  X  {items[j][1]}")
    for bb, d in items:
        if bb.x0 < edge or bb.y0 < edge or bb.x1 > W - edge or bb.y1 > H - edge:
            flags.append(f"text outside the figure: {d} extents={tuple(int(v) for v in bb.extents)} figure={W}x{H}")
    return flags


def load_function(base, spec, what):
    f = (Path(base) / spec["file"]).resolve()
    if not f.is_file():
        raise FileNotFoundError(f"{what}: loader file missing: {f}")
    mod_spec = importlib.util.spec_from_file_location(f"rr_visual_{abs(hash((str(f), what)))}", f)
    mod = importlib.util.module_from_spec(mod_spec)
    mod_spec.loader.exec_module(mod)
    if not hasattr(mod, spec["function"]):
        raise AttributeError(f"{what}: {f} has no function {spec['function']}")
    return getattr(mod, spec["function"])


class Visuals:
    """Renders every visual of a content file once into <outdir>/<id>.png (or .svg for an SVG file) and caches the path."""

    def __init__(self, cont, outdir):
        self.cont = cont
        self.out = Path(outdir)
        self.out.mkdir(parents=True, exist_ok=True)
        self.files = {}
        self.specs = cont.raw["visuals"]

    def get(self, vid, lang="en"):
        """Path of the rendered file for visual `vid`. Raises on any problem (see module doc)."""
        if vid in self.files:
            return self.files[vid]
        if vid == RESERVED_DIAGRAM:
            from rr_uml_mpl import diagram_figure
            fig = diagram_figure(self.cont.localized(lang)["diagram"])
            path = self._save_figure(vid, fig, "diagram")
        else:
            if vid not in self.specs:
                raise VisualError(f"unknown visual {vid!r}")
            v = self.specs[vid]
            if "chart" in v:
                path = self._chart(vid, v)
            else:
                fn = load_function(self.cont.dir, v["loader"], f"visual {vid}")
                got = fn(**v["loader"].get("args", {}))
                if isinstance(got, Figure):
                    path = self._save_figure(vid, got, f"visual {vid}")
                elif isinstance(got, (str, Path)):
                    path = self._file(vid, Path(got))
                else:
                    raise VisualError(f"visual {vid}: loader returned {type(got).__name__}; it must return a matplotlib Figure or the path of a PNG/SVG file")
        self.files[vid] = path
        return path

    def _chart(self, vid, v):
        from rr_figures import mpl_chart
        fig, ax = plt.subplots(figsize=(10, 5.6))
        ch = v["chart"]
        mpl_chart(ax, ch, self.cont.load_tables()[ch["stage"]], "#1f1f1f", "#0072B2", fontsize=14)
        fig.tight_layout()
        return self._save_figure(vid, fig, f"visual {vid}")

    def _save_figure(self, vid, fig, what):
        flags = figure_flags(fig)
        if flags:
            plt.close(fig)
            raise VisualError(f"{what}: figure layout problems:\n  " + "\n  ".join(sorted(set(flags))))
        for t in fig.findobj(Text):  # banned wording is also checked on text drawn inside a figure
            for pat in self.cont.banned:
                if t.get_text() and pat.search(t.get_text()):
                    plt.close(fig)
                    raise VisualError(f"{what}: banned wording /{pat.pattern}/ in figure text: {t.get_text()[:80]!r}")
        path = self.out / f"{vid.replace('@', '')}.png"
        fig.savefig(path, dpi=DPI, facecolor="white")
        plt.close(fig)
        return self._file(vid, path)

    def _file(self, vid, path):
        if not path.is_file():
            raise FileNotFoundError(f"visual {vid}: file not found: {path}")
        ext = path.suffix.lower()
        if ext == ".png":
            from PIL import Image
            with Image.open(path) as im:
                w, h = im.size
            if w < MIN_IMAGE_PX:
                raise VisualError(f"visual {vid}: {path} is {w} px wide, at least {MIN_IMAGE_PX} px needed (a visual is the main element)")
            return path.resolve()
        if ext == ".svg":
            head = path.read_text(encoding="utf8")[:4000]
            if "<svg" not in head:
                raise VisualError(f"visual {vid}: {path} is not an SVG file")
            return path.resolve()
        raise VisualError(f"visual {vid}: {path} must be a .png or .svg file")

    def png(self, vid, lang="en"):
        """A PNG for video frames and slides. An SVG visual is converted with cairosvg (raises when it is not installed)."""
        p = self.get(vid, lang)
        if p.suffix.lower() == ".png":
            return p
        try:
            import cairosvg
        except ImportError as e:
            raise ImportError(f"visual {vid} is an SVG file; video and slides need a PNG. python -m pip install cairosvg, or return a PNG") from e
        out = self.out / f"{vid}.svgconv.png"
        cairosvg.svg2png(url=str(p), write_to=str(out), output_width=1800)
        return self._file(vid, out)

    def size(self, vid, lang="en"):
        from PIL import Image
        with Image.open(self.png(vid, lang)) as im:
            return im.size
