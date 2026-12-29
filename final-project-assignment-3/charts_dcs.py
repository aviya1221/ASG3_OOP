"""Charts for our method against DCS, at the width of the text on an A4 page.

    python charts_dcs.py        writes charts/dcs-*.png

Every value is read from the results files of grid.py, why.py and lessons.py. The captions belong to the
paper; a first version of them is in notes/dcs-patterns.md.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                              # noqa: E402
import numpy as np                                           # noqa: E402
from matplotlib.patches import Patch                         # noqa: E402

import grid                                                  # noqa: E402
import lessons                                               # noqa: E402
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
# The map: percent, rounded -> color of the cell and of its number
STEPS = ((5, "under 5 %"), (10, "5 to 9 %"), (np.inf, "10 % or more"))
FASTER = {"ours": (("#dbe9fb", INK), ("#8fc0f5", INK), ("#1757ac", "white")),
          "DCS": (("#fde3d6", INK), ("#f7a981", INK), ("#b8480f", "white"))}
PLANNED, OTHERS = "#b9bec6", "#dcdfe4"                       # greys of the example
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


def cell_style(value):
    """Which color does a difference of this many percent get?"""
    size = abs(round(value))
    return FASTER["ours" if value < 0 else "DCS"][next(k for k, (top, _) in enumerate(STEPS) if size < top)]


def map_png():
    """Who is faster, and by how many percent: 20 buildings, 6 loads, 3 kinds of traffic."""
    prices, values = grid.table(grid.load_rows("check"), "RT900")
    diff = difference(values)[:, prices.index(why.PRICE)]
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 5.0), sharey=True)
    gap = 0.4                                                # between the heights
    tops = [f * (len(CARS) + gap) + c for f in range(len(HEIGHTS)) for c in range(len(CARS))]
    for ax, traffic in zip(axes, TRAFFIC):
        z = diff[pick(pattern=traffic)].reshape(len(tops), len(LOADS))
        for (row, x), v in np.ndenumerate(z):
            color, ink = cell_style(v)
            ax.add_patch(plt.Rectangle((x, tops[row]), 1, 1, facecolor=color, edgecolor="white", lw=1.2))
            ax.text(x + 0.5, tops[row] + 0.52, number(v) if round(v) else "0", ha="center", va="center",
                    fontsize=7, color=ink)
        ax.set_title(TITLES[traffic], fontsize=9.5, color=INK, pad=17)
        ax.text(0.5, 1.012, f"ours is faster in {(z < 0).sum()} of {z.size}", transform=ax.transAxes,
                ha="center", fontsize=7.5, color=INK2)
        ax.set(xticks=np.arange(len(LOADS)) + 0.5, xticklabels=[f"{100 * x:.0f}" for x in LOADS],
               yticks=np.array(tops) + 0.5, yticklabels=[str(c) for _ in HEIGHTS for c in CARS],
               xlim=(0, len(LOADS)), ylim=(tops[-1] + 1, 0))
        ax.tick_params(length=0, labelsize=7.5)
        ax.spines[:].set_visible(False)
    axes[1].set_xlabel(LOAD_LABEL)
    for f, floors in enumerate(HEIGHTS):
        axes[0].text(-1.0, f * (len(CARS) + gap) + len(CARS) / 2, f"{floors} floors", rotation=90, ha="center",
                     va="center", fontsize=8, color=INK)
    axes[0].text(-0.15, -0.35, "cars", ha="right", va="bottom", fontsize=7.5, color=INK2)
    for x, method, title in ((0.29, "ours", "Our method is faster (\u2212) by"), (0.76, "DCS", "DCS is faster (+) by")):
        fig.legend(handles=[Patch(color=color, label=label) for (color, _), (_, label) in zip(FASTER[method], STEPS)],
                   title=title, loc="lower center", bbox_to_anchor=(x, -0.005), ncols=3, frameon=False, fontsize=7.5,
                   title_fontsize=8.5, handlelength=1.3, columnspacing=1.2, handletextpad=0.5)
    fig.subplots_adjust(left=0.085, right=0.99, top=0.9, bottom=0.175, wspace=0.05)
    save(fig, "map")


def example_png():
    """One real choice: what it does to the route of two cars, and what each method makes of it."""
    mu, cars = lessons.example()
    fig, (route, cost) = plt.subplots(1, 2, figsize=(WIDTH, 2.35), sharey=True, width_ratios=(1.25, 1))
    for y, c in enumerate((cars[2], cars[1])):
        route.barh(y, c["end_before"], height=0.34, color=PLANNED, zorder=2)
        route.barh(y, c["longer"], left=c["end_before"] + 0.3, height=0.34, color=COLORS["ours"], zorder=2)
        route.text(c["end_after"] + 1.5, y, f"+{c['longer']:.1f} s", va="center", fontsize=8.5)
        for floor, t in dict((f, t) for f, t in c["stops"]).items():
            route.plot([t, t], [y + 0.17, y + 0.25], color=INK2, lw=1, zorder=3)
            route.text(t, y + 0.28, str(floor) if floor else "lobby", ha="center", va="top", fontsize=7.5,
                       color=INK if floor == 3 else INK2, fontweight="bold" if floor == 3 else "normal")
        left = 0
        for value, color in ((c["own"], PLANNED), (c["others"], OTHERS), (mu * c["longer"], COLORS["ours"])):
            if value:
                cost.barh(y, value - 0.3, left=left, height=0.34, color=color, zorder=2)
                narrow = value < 6                           # no room inside: write it to the right
                cost.text(left + (value + 1 if narrow else value / 2), y, f"{value:.1f}", va="center", fontsize=7.5,
                          ha="left" if narrow else "center", zorder=3,
                          color="white" if color == COLORS["ours"] and not narrow else INK)
            left += value
        for x, value, name, color in ((c["DCS"], c["DCS"], "DCS", "#b8480f"), (left, left, "ours", "#1757ac")):
            best = min((cars[1], cars[2]), key=lambda o: o[name]) is c
            side = "right" if name == "DCS" else "left"
            cost.text(x + (-0.5 if side == "right" else 0.2), y + 0.24, f"{name} {value:.1f}", ha=side, va="top",
                      fontsize=8, color=color, fontweight="bold" if best else "normal")
    route.set(yticks=(0, 1), yticklabels=("Car A", "Car B"), ylim=(1.6, -0.4), xlim=(0, 76), xticks=range(0, 61, 20))
    route.set_xlabel("Seconds from now, with the stops (floors)")
    route.set_title("1. The route of the car", fontsize=9.5, loc="left")
    cost.set(xlim=(0, 82), xticks=range(0, 61, 20))
    cost.set_xlabel("Cost (seconds); the lowest wins")
    cost.set_title("2. The cost of the choice", fontsize=9.5, loc="left")
    for ax in (route, cost):
        ax.tick_params(length=0, labelsize=7.5)
        ax.tick_params(axis="y", labelsize=9, labelcolor=INK)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#c2c2c2")
    route.legend(handles=[Patch(color=PLANNED, label="planned before"), Patch(color=COLORS["ours"], label="added by the passenger")],
                 loc="upper center", bbox_to_anchor=(0.45, -0.27), ncols=2, frameon=False, fontsize=7.5, handlelength=1.2)
    cost.legend(handles=[Patch(color=PLANNED, label="own time"), Patch(color=OTHERS, label="delay to others"),
                         Patch(color=COLORS["ours"], label="our price")],
                loc="upper center", bbox_to_anchor=(0.46, -0.27), ncols=3, frameon=False, fontsize=7.5, handlelength=1.2,
                columnspacing=1.2)
    fig.subplots_adjust(left=0.07, right=0.995, top=0.9, bottom=0.3, wspace=0.05)
    save(fig, "example")


def queue_png():
    """The overloaded morning in one building, minute by minute."""
    rows, names = lessons.load_rows("queue"), list(why.RULES)
    table = {c: lessons.queue_table(rows, c) for c in ("mu", "waiting", "trips", "trip_floors")}
    minute = np.arange(0, 3601, lessons.STEP) / 60
    panels = (("1. The price of a second", minute, table["mu"], (-0.15, 5), (0, 2, 4), "{:.1f}"),
              ("2. Target floors per departure", minute[1:] - 2.5, table["trip_floors"][:, 1:] / table["trips"][:, 1:],
               (2.5, 5), (3, 4, 5), "{:.1f}"),
              ("3. People waiting", minute, table["waiting"], (-6, 200), (0, 50, 100, 150), "{:.0f}"))
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 2.6))
    marks = {"DCS": "s", **MARKERS}
    for ax, (title, x, values, limits, ticks, form) in zip(axes, panels):
        for name in ("DCS", "limited", "ours"):
            y = values[names.index(name)]
            ax.plot(x, y, color=COLORS[name], lw=1.8, marker=marks[name], markevery=(int(len(x) % 2 == 0), 2), ms=5,
                    mec="white", mew=0.7, label=NAMES[name], zorder=3)
            close = {"DCS": 4, "limited": -4}.get(name, 0) if "floors" in title else 0       # two ends that nearly meet
            ax.annotate(form.format(y[-1]) if y[-1] else "0", (x[-1], y[-1]), (6, close), textcoords="offset points",
                        va="center", fontsize=8.5)
        ax.set(xticks=(0, 20, 40, 60), xlim=(-2, 72), ylim=limits, yticks=ticks)
        ax.set_title(title, fontsize=9.2, loc="left")
        plain(ax)
        ax.tick_params(labelsize=7.5)
    axes[1].set_xlabel("Minute")
    handles, labels = axes[0].get_legend_handles_labels()
    order = [labels.index(NAMES[n]) for n in ("ours", "limited", "DCS")]
    fig.legend([handles[k] for k in order], [labels[k] for k in order], loc="lower center", ncols=3, frameon=False,
               fontsize=8.5)
    fig.subplots_adjust(left=0.045, right=0.995, top=0.91, bottom=0.27, wspace=0.17)
    save(fig, "queue")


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
    example_png()
    queue_png()
    weight_png()
    gain_png()
    loss_png()
