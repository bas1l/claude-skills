"""Loaders for content.example.yaml. MADE-UP data from a seeded generator: a toy pipeline, not a real study.
A loader is a plain function returning a dict column -> list (all columns the same length). Real projects point
their loaders at the real files their pipeline wrote, and raise if a file or column is missing."""
import random

SENTINEL = -999.0  # a made-up "sensor dropout" value


def load_raw(n=120, seed=7):
    rng = random.Random(seed)
    x = [round(rng.uniform(0, 10), 3) for _ in range(n)]
    y = [round(2 * xi + 1 + rng.gauss(0, 1.2), 3) for xi in x]
    for i in range(0, n, 17):  # every 17th reading is a dropout
        y[i] = SENTINEL
    return {"x": x, "y": y}


def load_cleaned(**kw):
    raw = load_raw(**kw)
    keep = [i for i, v in enumerate(raw["y"]) if v > -100]
    if not keep:
        raise ValueError("no valid readings left")
    return {"x": [raw["x"][i] for i in keep], "y": [raw["y"][i] for i in keep]}


def fit_line(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x)
    return slope, my - slope * mx


def load_fit(**kw):
    c = load_cleaned(**kw)
    slope, icpt = fit_line(c["x"], c["y"])
    y_hat = [slope * a + icpt for a in c["x"]]
    return {"x": c["x"], "y_hat": [round(v, 4) for v in y_hat], "residual": [round(b - h, 4) for b, h in zip(c["y"], y_hat)]}


def load_outcome(**kw):
    c = load_cleaned(**kw)
    f = load_fit(**kw)
    slope, icpt = fit_line(c["x"], c["y"])
    rmse = (sum(r * r for r in f["residual"]) / len(f["residual"])) ** 0.5
    return {"metric": ["slope", "intercept", "rmse"], "value": [round(slope, 4), round(icpt, 4), round(rmse, 4)]}


# ---- visuals (made up): functions named in `visuals:` of content.example.yaml. Each returns a matplotlib Figure
# (or the path of a PNG/SVG file). Real projects draw their own plots from their own data here.
def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def fig_reading():
    """Definition schematic: one reading is one pair (x, y); the worked pair is drawn and labelled."""
    plt = _plt()
    c = load_cleaned()
    fig, ax = plt.subplots(figsize=(10, 5.6), layout="constrained")
    ax.scatter(c["x"], c["y"], s=18, color="#9aa7b4", label="readings (made up)")
    i = 10
    ax.scatter([c["x"][i]], [c["y"][i]], s=120, color="#D55E00", zorder=3, label="one reading = one pair")
    ax.annotate(f"(x, y) = ({c['x'][i]:.1f}, {c['y'][i]:.1f})", (c["x"][i], c["y"][i]), xytext=(c["x"][i] + 1.2, c["y"][i] + 6), fontsize=14,
                arrowprops=dict(arrowstyle="->"))
    ax.set_xlabel("x: input (made up)", fontsize=14)
    ax.set_ylabel("y: sensor output (made up)", fontsize=14)
    ax.legend(loc="upper left", fontsize=12)
    return fig


def fig_dropout(mode="raw"):
    """mode raw: dropouts marked; rule: the keep-above-threshold rule drawn; double: twice the dropouts, same rule."""
    plt = _plt()
    raw = load_raw()
    xs, ys = list(raw["x"]), list(raw["y"])
    if mode == "double":
        for i in range(8, len(ys), 17):
            ys[i] = SENTINEL
    fig, ax = plt.subplots(figsize=(10, 5.6), layout="constrained")
    ok = [(a, b) for a, b in zip(xs, ys) if b > -100]
    bad = [(a, b) for a, b in zip(xs, ys) if b <= -100]
    ax.scatter(*zip(*ok), s=18, color="#0072B2", label=f"kept: {len(ok)} readings")
    ax.scatter(*zip(*bad), s=70, marker="x", color="#D55E00", label=f"dropouts: {len(bad)} readings (y = -999)")
    if mode in ("rule", "double"):
        ax.axhline(-100, color="#1f1f1f", ls="--", lw=2)
        ax.text(0.2, -80, "threshold: keep y above -100", fontsize=13)
    ax.set_xlabel("x: input (made up)", fontsize=14)
    ax.set_ylabel("y: sensor output (made up)", fontsize=14)
    ax.legend(loc="center right", fontsize=12)
    return fig


def fig_dropout_counts():
    """Result schematic: readings before and after the dropout check (paired bars)."""
    plt = _plt()
    raw, cl = load_raw(), load_cleaned()
    fig, ax = plt.subplots(figsize=(10, 5.6), layout="constrained")
    labs, vals = ["as delivered", "after the check"], [len(raw["x"]), len(cl["x"])]
    ax.bar(labs, vals, color=["#9aa7b4", "#0072B2"], edgecolor="#1f1f1f", width=0.5)
    for k, v in enumerate(vals):
        ax.text(k, v + 2, str(v), ha="center", fontsize=16)
    ax.set_ylabel("readings (made up)", fontsize=14)
    ax.set_ylim(0, max(vals) * 1.15)
    ax.tick_params(labelsize=14)
    return fig


def fig_slope(curved=False):
    """Slope schematic: cleaned readings, the fitted line and a slope triangle; curved=True adds a made-up curve for comparison."""
    plt = _plt()
    import numpy as np
    c = load_cleaned()
    slope, icpt = fit_line(c["x"], c["y"])
    fig, ax = plt.subplots(figsize=(10, 5.6), layout="constrained")
    ax.scatter(c["x"], c["y"], s=16, color="#9aa7b4", label="cleaned readings (made up)")
    xx = np.linspace(0, 10, 50)
    ax.plot(xx, slope * xx + icpt, color="#0072B2", lw=3, label=f"line: slope {slope:.2f}")
    if curved:
        ax.plot(xx, slope * xx + icpt + 0.04 * (xx - 5) ** 2 - 1, color="#D55E00", lw=3, ls="--", label="made-up curve (not fitted)")
    else:
        ax.plot([4, 6, 6], [slope * 4 + icpt, slope * 4 + icpt, slope * 6 + icpt], color="#D55E00", lw=2.5)
        ax.text(6.15, slope * 5 + icpt - 1.5, f"rise {2 * slope:.1f}", fontsize=13)
        ax.text(4.6, slope * 4 + icpt - 3.2, "run 2", fontsize=13)
    ax.set_xlabel("x: input (made up)", fontsize=14)
    ax.set_ylabel("y: sensor output (made up)", fontsize=14)
    ax.legend(loc="upper left", fontsize=12)
    return fig


def fig_question():
    """Question schematic: readings go in, one line and its slope come out."""
    plt = _plt()
    fig, ax = plt.subplots(figsize=(10, 5.6), layout="constrained")
    ax.axis("off")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5)
    for x, t in ((1.5, "readings\n(some dropouts)"), (5, "remove\ndropouts"), (8.5, "one line:\nslope?")):
        ax.text(x, 2.5, t, ha="center", va="center", fontsize=17, bbox=dict(boxstyle="round,pad=0.6", fc="#e8f1fa", ec="#1f1f1f"))
    for a, b in ((2.9, 3.6), (6.4, 7.1)):
        ax.annotate("", xy=(b, 2.5), xytext=(a, 2.5), arrowprops=dict(arrowstyle="-|>", lw=2.5))
    ax.text(5, 0.7, "made-up schematic", ha="center", fontsize=13, color="#5b5b5b")
    return fig
