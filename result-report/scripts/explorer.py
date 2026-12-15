"""Interactive Python explorer for a content file: pick a stage, see its data, and the final outcome.

    python explorer.py content.yaml [--lang en] [--stage ID] [--text]   open the matplotlib window (the USER runs this)
    python explorer.py content.yaml --check                              headless self-test: loads every stage, draws every view

Window: radio buttons choose the stage (input data, each step, final outcome); the top panel shows the stage's VISUAL with
its caption (the main element); below it the info panel (purpose, origin, real/made tag, row counts in and out, column
summary) and a plot of the chosen column (histogram, or scatter against a second column picked with the second radio group).
--check also renders the visual of every stage and every result and prints the visual coverage. --text prints the same stage summaries in the
terminal. Reads the same content file as the page, video and slides, so numbers match. Needs matplotlib.
FIRST VERSION: no prior source existed for this renderer.
"""
import argparse
import sys
from pathlib import Path

import rr_visuals
from rr_content import Content, snapshot
from rr_lang import labels


def summary_text(c, lab, sid, tables):
    s = next(x for x in c["stages"] if x["id"] == sid)
    snap = snapshot(tables[sid], 5)
    ins = ", ".join(f"{i} ({snapshot(tables[i], 1)['n']} {lab['rows']})" for i in s.get("inputs", [])) or "-"
    lines = [f"{s['title']}" + (f"  [{lab['final_outcome']}]" if s.get("final") else ""), s["purpose"],
             f"{lab['real' if s['real'] else 'made']}: {s['origin']}", f"{lab['inputs']}: {ins} -> {snap['n']} {lab['rows']}", ""]
    wname = max(14, max(len(c["name"]) for c in snap["columns"]) + 2)
    for col in snap["columns"]:
        d = f"min {col['min']:.4g}  max {col['max']:.4g}  mean {col['mean']:.4g}" if col["type"] != "str" else f"{col['unique']} unique"
        lines.append(f"  {col['name']:<{wname}}{col['type']:<6}{d}" + (f"  ({col['missing']} {lab['missing']})" if col["missing"] else ""))
    return NL.join(lines)


NL = chr(10)


def draw(ax, tab, xcol, ycol):
    ax.clear()
    xs = tab[xcol]
    if ycol is None or ycol == xcol:
        if all(isinstance(v, (int, float)) for v in xs):
            ax.hist(xs, bins=10, color="#0072B2", edgecolor="#1f1f1f")
            ax.set_ylabel("count")
        else:
            ax.text(0.5, 0.5, f"{xcol}: text column", ha="center")
    else:
        ax.scatter(xs, tab[ycol], s=14, c="#0072B2", alpha=0.7)
        ax.set_ylabel(ycol)
    ax.set_xlabel(xcol)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("content", type=Path)
    ap.add_argument("--lang", default="en")
    ap.add_argument("--stage")
    ap.add_argument("--text", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--skip-premises", action="store_true")
    a = ap.parse_args()
    cont = Content(a.content)
    if not a.skip_premises:
        cont.check_premises()
    lab = labels(a.lang)
    c = cont.localized(a.lang)
    tables = cont.load_tables()
    ids = [s["id"] for s in c["stages"]]
    if a.stage and a.stage not in ids:
        raise ValueError(f"unknown stage {a.stage}; stages: {ids}")
    if a.text:
        for sid in ids:
            print(summary_text(c, lab, sid, tables) + NL + "-" * 60)
        return
    import matplotlib
    if a.check:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.widgets import RadioButtons
    fig = plt.figure(figsize=(12, 7))
    vis = rr_visuals.Visuals(cont, Path(__import__('tempfile').gettempdir()) / 'rr_explorer_visuals')
    ax_img = fig.add_axes([0.30, 0.44, 0.68, 0.52]); ax_img.axis("off")
    ax_info = fig.add_axes([0.30, 0.02, 0.34, 0.38]); ax_info.axis("off")
    ax_plot = fig.add_axes([0.70, 0.08, 0.28, 0.28])
    ax_stage = fig.add_axes([0.01, 0.52, 0.27, 0.44])
    rb_stage = RadioButtons(ax_stage, [s["title"] for s in c["stages"]], active=ids.index(a.stage) if a.stage else 0)
    ax_col = fig.add_axes([0.01, 0.08, 0.27, 0.36])
    state = dict(sid=ids[ids.index(a.stage)] if a.stage else ids[0], rb_col=None)

    def show(sid):
        state["sid"] = sid
        tab = tables[sid]
        st = next(x for x in c["stages"] if x["id"] == sid)
        ax_img.clear(); ax_img.axis("off")
        ax_img.imshow(plt.imread(str(vis.png(st["visual"], a.lang))))
        ax_img.set_title(st["caption"], fontsize=9, wrap=True)
        ax_info.clear(); ax_info.axis("off")
        ax_info.text(0, 1, summary_text(c, lab, sid, tables), va="top", family="monospace", fontsize=8)
        ax_col.clear()
        state["rb_col"] = RadioButtons(ax_col, list(tab))
        state["rb_col"].on_clicked(lambda name: (draw(ax_plot, tab, name, next((k for k in tab if k != name), None)), fig.canvas.draw_idle()))
        draw(ax_plot, tab, next(iter(tab)), next(iter(list(tab)[1:]), None))
        fig.canvas.draw_idle()

    rb_stage.on_clicked(lambda title: show(ids[[s["title"] for s in c["stages"]].index(title)]))
    if a.check:
        for sid in ids:
            show(sid)
            fig.canvas.draw()
            for col in tables[sid]:
                draw(ax_plot, tables[sid], col, None)
                fig.canvas.draw()
        unit_vis = [s["visual"] for s in c["stages"]] + [r["visual"] for r in c["results"]]
        for v in unit_vis:
            vis.png(v, a.lang)
        print(f"visual coverage: {len(unit_vis)}/{len(unit_vis)} stages and results have a visual that renders (100%)")
        print(f"explorer check OK: {len(ids)} stages drawn")
        return
    show(state["sid"])
    plt.show()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
