"""Charts for our method against DCS, at the width of the text on an A4 page.

    python charts_dcs.py        writes charts/dcs-*.png

Every value is read from the results files of grid.py and why.py. The captions belong to the
paper; a first version of them is in notes/dcs-patterns.md.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                              # noqa: E402
import numpy as np                                           # noqa: E402
from matplotlib.colors import LinearSegmentedColormap        # noqa: E402

import grid                                                  # noqa: E402
import why                                                   # noqa: E402
from bench import ROOT                                       # noqa: E402
from grid import CARS, GRID, HEIGHTS, LOADS, PRICES, TRAFFIC, difference    # noqa: E402

OUT = ROOT / "charts"
WIDTH, DPI = 6.7, 300                                        # inches: A4 with 20 mm margins
TITLES = {"uppeak": "Morning (up-peak)", "lunch": "Lunch", "downpeak": "Evening (down-peak)"}
INK, INK2, LINE = "#191919", "#666666", "#e7e7e7"
COLORS = {"DCS": "#f47230", "ours": "#257de0", "limited": "#00b894"}
NAMES = {"DCS": "DCS", "ours": "Our method", "limited": "Our method with a limit on the price"}
MARKERS = {"ours": "o", "limited": "^"}
LOAD_COLORS = ("#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96", "#0b2c5c")     # light to dark
BLUE_ORANGE = LinearSegmentedColormap.from_list(
    "difference", ["#1757ac", "#84b9f3", "#efefef", "#f9b590", "#b8480f"])
LOAD_LABEL = "Load (% of capacity)"

plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 8.5, "text.color": INK,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2})


def number(value, digits=0):
    return f"{value:+.{digits}f}".replace("-", "\u2212")


def plain(ax):
    """Thin horizontal lines, no box."""
    ax.yaxis.grid(color=LINE, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#c2c2c2")


def save(fig, name):
    fig.savefig(OUT / f"dcs-{name}.png", dpi=DPI)
    plt.close(fig)


def pick(**wanted):
    """Which scenarios of GRID have these properties?"""
    return np.array([all(sc[grid.SCENARIO.index(k)] == v for k, v in wanted.items()) for sc in GRID])


def map_png():
    """Where each method is faster: 20 buildings, 6 loads, 3 kinds of traffic."""
    prices, values = grid.table(grid.load_rows("check"), "RT900")
    diff = difference(values)[:, prices.index(why.PRICE)]
    limit = 30
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 4.6), sharey=True)
    gap = 0.35                                               # between the heights
    tops = [f * (len(CARS) + gap) + c for f in range(len(HEIGHTS)) for c in range(len(CARS))]
    for ax, traffic in zip(axes, TRAFFIC):
        z = diff[pick(pattern=traffic)].reshape(len(HEIGHTS), len(CARS), len(LOADS))
        for f in range(len(HEIGHTS)):
            y = np.arange(len(CARS) + 1) + f * (len(CARS) + gap)
            image = ax.pcolormesh(np.arange(len(LOADS) + 1), y, z[f], cmap=BLUE_ORANGE, vmin=-limit,
                                  vmax=limit, edgecolors="white", linewidth=1.2)
            for (c, x), v in np.ndenumerate(z[f]):
                if v > 0:                                    # only where DCS is faster
                    ax.text(x + 0.5, y[c] + 0.52, number(v) if v >= 0.5 else "+0", ha="center", va="center",
                            fontsize=7, color="white" if v > 0.7 * limit else INK)
        won = (z < 0).sum()
        ax.set_title(TITLES[traffic], fontsize=9.5, color=INK, pad=17)
        ax.text(0.5, 1.012, f"mean {number(z.mean(), 1)} %, faster in {won} of {z.size}", transform=ax.transAxes,
                ha="center", fontsize=7.5, color=INK2)
        ax.set(xticks=np.arange(len(LOADS)) + 0.5, xticklabels=[f"{100 * x:.0f}" for x in LOADS],
               yticks=np.array(tops) + 0.5, yticklabels=[str(c) for _ in HEIGHTS for c in CARS])
        ax.tick_params(length=0, labelsize=7.5)
        ax.spines[:].set_visible(False)
    axes[0].invert_yaxis()
    axes[1].set_xlabel(LOAD_LABEL)
    for f, floors in enumerate(HEIGHTS):
        axes[0].text(-1.0, f * (len(CARS) + gap) + len(CARS) / 2, f"{floors} floors", rotation=90, ha="center",
                     va="center", fontsize=8, color=INK)
    axes[0].text(-0.15, -0.35, "cars", ha="right", va="bottom", fontsize=7.5, color=INK2)
    fig.subplots_adjust(left=0.085, right=0.885, top=0.89, bottom=0.095, wspace=0.07)
    bar = fig.colorbar(image, cax=fig.add_axes([0.905, 0.25, 0.013, 0.48]), extend="both", ticks=[-30, -15, 0, 15, 30])
    bar.set_ticklabels(["\u221230 %", "\u221215 %", "0", "+15 %", "+30 %"])
    bar.ax.tick_params(length=0, labelsize=7.5)
    bar.outline.set_visible(False)
    save(fig, "map")


def weight_png():
    """The effect of the load price, one line for each load; the dot is the best price."""
    diff = difference(grid.table(grid.load_rows("search"), "RT900")[1])
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 2.8), sharey=True)
    x = np.arange(len(PRICES))
    for ax, traffic in zip(axes, TRAFFIC):
        for load, color in zip(LOADS, LOAD_COLORS):
            y = diff[pick(pattern=traffic, load=load)].mean(axis=0)
            ax.plot(x, y, color=color, lw=1.8, label=f"{100 * load:.0f}", zorder=3)
            best = y.argmin()
            ax.plot(best, y[best], "o", ms=7, color=color, mec="white", mew=1.2, zorder=4)
        ax.axhline(0, color=INK2, lw=1.2, dashes=(5, 3.3), zorder=2)
        ax.set(xticks=x, xticklabels=[f"{p:g}".lstrip("0") or "0" for p in PRICES], ylim=(-15, 25),
               yticks=[-10, 0, 10, 20])
        ax.set_yticklabels(["\u221210 %", "0", "+10 %", "+20 %"])
        ax.set_title(TITLES[traffic], fontsize=9.5, loc="left")
        plain(ax)
        ax.tick_params(labelsize=7.5)
    axes[0].text(0, 0.7, "DCS", fontsize=7.5, color=INK2, va="bottom")
    axes[0].set_ylabel("RT900 against DCS")
    axes[1].set_xlabel("Load price")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncols=len(LOADS), frameon=False,
               title=LOAD_LABEL, title_fontsize=8, fontsize=8, handlelength=1.6, columnspacing=1.6,
               bbox_to_anchor=(0.5, -0.03))
    fig.subplots_adjust(left=0.09, right=0.99, top=0.91, bottom=0.29, wspace=0.08)
    save(fig, "weight")


def loss_png():
    """Why our method loses in the overloaded morning, with and without a limit on the price of a
    second. Mean of the 20 buildings."""
    rows, names, morning = why.load_rows("rules"), list(why.RULES), pick(pattern="uppeak")
    value = {c: why.table(rows, c, names)[morning] for c in ("mu", "trips", "trip_floors", "RT900")}
    floors = value["trip_floors"].mean(axis=1) / value["trips"].mean(axis=1)
    panels = (("1. The price of a second", "mu", value["mu"].mean(axis=1), (0, 5.5), ""),
              ("2. Target floors per departure", "Against DCS", 100 * (floors / floors[:, :1] - 1), (-7, 17), " %"),
              ("3. Time to destination (RT900)", "Against DCS", difference(value["RT900"]), (-7, 17), " %"))
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 2.75))
    x = [100 * v for v in LOADS]
    for ax, (title, unit, values, limits, percent) in zip(axes, panels):
        mean = values.reshape(-1, len(LOADS), len(names)).mean(axis=0)
        for name in ("limited", "ours"):
            y = mean[:, names.index(name)]
            ax.plot(x, y, color=COLORS[name], lw=1.8, marker=MARKERS[name], ms=6, mec="white", mew=0.8, zorder=3,
                    label=NAMES[name])
            ax.annotate(number(y[-1]) + percent if percent else f"{y[-1]:.1f}", (x[-1], y[-1]), (7, 0),
                        textcoords="offset points", va="center", fontsize=8.5)
        if percent:
            ax.axhline(0, color=INK2, lw=1.2, dashes=(5, 3.3), zorder=2)
            ax.text(48, -0.5, "DCS", fontsize=7.5, color=INK2, va="top")
            ax.set_yticks([-5, 0, 5, 10, 15], [number(v) + percent if v else "0" for v in (-5, 0, 5, 10, 15)])
        ax.set(xticks=x, xlim=(46, 163 if percent else 146), ylim=limits)
        ax.set_title(title, fontsize=9.2, loc="left")
        ax.set_ylabel(unit)
        plain(ax)
        ax.tick_params(labelsize=7.5)
    axes[1].set_xlabel(LOAD_LABEL)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles[::-1], labels[::-1], loc="lower center", ncols=2, frameon=False, fontsize=8.5)
    fig.subplots_adjust(left=0.055, right=0.99, top=0.91, bottom=0.27, wspace=0.34)
    save(fig, "loss")


def gain_png(load=1.0):
    """Why our method is faster: what one different choice changes, and what the next passenger finds."""
    choices = why.load_rows("choices")
    fig, (left, right) = plt.subplots(1, 2, figsize=(WIDTH, 2.6), width_ratios=(1.15, 1))
    bars = {"Pickup of the\nnew passenger": ("pickup", "sooner"), "Extra route\nof the car": ("longer", "less"),
            "Delay to its other\npassengers, in total": ("others", "more")}
    for y, (column, word) in enumerate(bars.values()):
        value = np.mean([why.group(choices, t, load, "ours", column) for t in TRAFFIC])
        left.barh(y, value, height=0.42, color=COLORS["ours"], zorder=3)
        left.annotate(f"{abs(value):.0f} s {word}", (value, y),
                      (5 if value > 0 else -5, 0), textcoords="offset points", va="center",
                      ha="left" if value > 0 else "right", fontsize=8.5)
    left.axvline(0, color="#c2c2c2", lw=1, zorder=4)
    left.set(yticks=range(len(bars)), yticklabels=list(bars), xticks=[], xlim=(-66, 58), ylim=(2.6, -0.6))
    left.set_title("1. One choice, compared with DCS", fontsize=9.5, loc="left")
    left.tick_params(length=0, labelsize=8.5, labelcolor=INK)
    left.spines[:].set_visible(False)

    x, width = np.arange(len(TRAFFIC)), 0.3
    for side, name in ((-1, "DCS"), (1, "ours")):
        y = [why.group(choices, t, load, name, "work") for t in TRAFFIC]
        right.bar(x + side * (width / 2 + 0.012), y, width, color=COLORS[name], label=NAMES[name], zorder=3)
        for a, b in zip(x, y):
            right.text(a + side * (width / 2 + 0.012), b + 2, f"{b:.0f}", ha="center", va="bottom", fontsize=8.5)
    right.set(xticks=x, xticklabels=["Morning", "Lunch", "Evening"], ylim=(0, 155), yticks=[0, 50, 100])
    right.set_ylabel("Seconds")
    right.set_title("2. Route left per car at the next call", fontsize=9.5, loc="left")
    plain(right)
    right.legend(loc="upper right", ncols=2, frameon=False, fontsize=8, borderaxespad=0.1, handlelength=1)
    fig.subplots_adjust(left=0.18, right=0.99, top=0.89, bottom=0.1, wspace=0.17)
    save(fig, "gain")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    map_png()
    weight_png()
    gain_png()
    loss_png()
