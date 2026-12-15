"""Figures drawn from stage data: inline SVG (page) and matplotlib (video frames, slide images).
Types: scatter, line, bar, hist. All numbers come from the stage table; nothing is typed."""
import html
import math

PALETTE = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#56B4E9", "#CC79A7"]  # Okabe-Ito


def series(fig, tab):
    for k in ("x", "y"):
        if k in fig and fig[k] not in tab:
            raise KeyError(f"figure column {fig[k]!r} not in stage data (columns: {list(tab)})")
    xs = tab[fig["x"]]
    if fig["type"] == "hist":
        return xs, None
    return xs, tab[fig["y"]]


def nice_ticks(lo, hi, n=5):
    if hi <= lo:
        hi = lo + 1
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = min((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw), default=mag)
    t = math.ceil(lo / step) * step
    out = []
    while t <= hi + 1e-9:
        out.append(round(t, 10))
        t += step
    return out


def fmt_tick(v):
    return f"{v:.3g}"


def hist_bins(xs, nb=10):
    lo, hi = min(xs), max(xs)
    if hi == lo:
        hi = lo + 1
    w = (hi - lo) / nb
    counts = [0] * nb
    for x in xs:
        counts[min(nb - 1, int((x - lo) / w))] += 1
    return lo, w, counts


def svg_chart(fig, tab, uid, max_points=400, W=560, H=300):
    xs, ys = series(fig, tab)
    n = len(xs)
    step = max(1, math.ceil(n / max_points))
    L, R, T, B = 56, 14, 14, 44
    pw, ph = W - L - R, H - T - B
    p = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(fig.get("title", fig["type"] + " chart"))}">']
    if fig["type"] == "hist":
        lo, w, counts = hist_bins(xs)
        xlo, xhi, ylo, yhi = lo, lo + w * len(counts), 0, max(counts)
    elif fig["type"] == "bar":
        xlo, xhi, ylo, yhi = -0.5, len(xs) - 0.5, min(0, min(ys)), max(ys)
    else:
        xlo, xhi, ylo, yhi = min(xs), max(xs), min(ys), max(ys)
    if xhi == xlo:
        xhi = xlo + 1
    if yhi == ylo:
        yhi = ylo + 1
    sx = lambda v: L + (v - xlo) / (xhi - xlo) * pw
    sy = lambda v: T + ph - (v - ylo) / (yhi - ylo) * ph
    for t in nice_ticks(ylo, yhi):
        p.append(f'<line class="grid" x1="{L}" x2="{L + pw}" y1="{sy(t):.1f}" y2="{sy(t):.1f}"/><text class="tk" x="{L - 6}" y="{sy(t) + 4:.1f}" text-anchor="end">{fmt_tick(t)}</text>')
    if fig["type"] != "bar":
        for t in nice_ticks(xlo, xhi):
            p.append(f'<text class="tk" x="{sx(t):.1f}" y="{T + ph + 16}" text-anchor="middle">{fmt_tick(t)}</text>')
    p.append(f'<rect class="frame" x="{L}" y="{T}" width="{pw}" height="{ph}"/>')
    if fig["type"] == "scatter":
        for i in range(0, n, step):
            p.append(f'<circle class="pt" cx="{sx(xs[i]):.1f}" cy="{sy(ys[i]):.1f}" r="2.6"/>')
    elif fig["type"] == "line":
        order = sorted(range(0, n, step), key=lambda i: xs[i])
        p.append('<polyline class="ln" points="' + " ".join(f"{sx(xs[i]):.1f},{sy(ys[i]):.1f}" for i in order) + '"/>')
    elif fig["type"] == "bar":
        bw = pw / len(xs) * 0.6
        for i, (lab, v) in enumerate(zip(xs, ys)):
            p.append(f'<rect class="bar" x="{sx(i) - bw / 2:.1f}" y="{min(sy(v), sy(0)):.1f}" width="{bw:.1f}" height="{abs(sy(v) - sy(0)):.1f}"/>')
            p.append(f'<text class="tk" x="{sx(i):.1f}" y="{T + ph + 16}" text-anchor="middle">{html.escape(str(lab))}</text>')
    else:
        for i, c in enumerate(counts):
            p.append(f'<rect class="bar" x="{sx(lo + i * w) + 1:.1f}" y="{sy(c):.1f}" width="{pw / len(counts) - 2:.1f}" height="{sy(0) - sy(c):.1f}"/>')
    p.append(f'<text class="ax" x="{L + pw / 2}" y="{H - 6}" text-anchor="middle">{html.escape(fig.get("x_label", fig["x"]))}</text>')
    ylab = fig.get("y_label", fig.get("y", "count"))
    p.append(f'<text class="ax" transform="translate(12,{T + ph / 2}) rotate(-90)" text-anchor="middle">{html.escape(ylab)}</text>')
    p.append("</svg>")
    return "".join(p)


def mpl_chart(ax, fig, tab, ink, accent, max_points=400, fontsize=16):
    xs, ys = series(fig, tab)
    n = len(xs)
    step = max(1, math.ceil(n / max_points))
    if fig["type"] == "scatter":
        ax.scatter(xs[::step], ys[::step], s=26, c=accent, alpha=0.7, edgecolor="none")
    elif fig["type"] == "line":
        order = sorted(range(0, n, step), key=lambda i: xs[i])
        ax.plot([xs[i] for i in order], [ys[i] for i in order], color=accent, lw=3)
    elif fig["type"] == "bar":
        ax.bar(range(len(xs)), ys, color=accent, edgecolor=ink, lw=1.5, width=0.6)
        ax.set_xticks(range(len(xs)))
        ax.set_xticklabels([str(x) for x in xs])
    else:
        ax.hist(xs, bins=10, color=accent, edgecolor=ink, lw=1.2)
    ax.set_xlabel(fig.get("x_label", fig["x"]), fontsize=fontsize)
    ax.set_ylabel(fig.get("y_label", fig.get("y", "count")), fontsize=fontsize)
    ax.tick_params(labelsize=fontsize - 2)
