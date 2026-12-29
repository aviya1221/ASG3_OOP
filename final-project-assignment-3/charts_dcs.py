"""Charts for our method against DCS, at the width of the text on an A4 page. One message in each.

    python charts_dcs.py        writes charts/dcs-*.png

Every value is read from the results files of grid.py, why.py and lessons.py. The captions belong to the
paper; a first version of them is in notes/dcs-patterns.md.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                              # noqa: E402
import numpy as np                                           # noqa: E402
from matplotlib.patches import FancyBboxPatch                # noqa: E402

import grid                                                  # noqa: E402
import lessons                                               # noqa: E402
import why                                                   # noqa: E402
from bench import ROOT                                       # noqa: E402
from grid import GRID, LOADS, PRICES, difference             # noqa: E402

OUT = ROOT / "charts"
WIDTH, DPI = 6.7, 300                                        # inches: A4 with 20 mm margins
INK, INK2, LINE = "#191919", "#666666", "#e7e7e7"
COLORS = {"DCS": "#f47230", "ours": "#257de0", "limited": "#00b894"}
NAME = {"DCS": "#b8480f", "ours": "#1757ac"}                   # the same two, dark enough for text
MORNING, REST = "#1757ac", "#7d8694"
CAR = "#5b6472"
PEOPLE = {"1": "#7b3fa0", "2": "#0b7a5e"}                     # the two passengers of the example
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


def overview_png():
    """The result in one look: faster everywhere, except in the overloaded morning."""
    prices, values = grid.table(grid.load_rows("check"), "RT900")
    diff = difference(values)[:, prices.index(why.PRICE)]
    fig, ax = plt.subplots(figsize=(WIDTH, 2.7))
    x = [100 * v for v in LOADS]
    ax.axhspan(0, 20, color="#fdf0e9", zorder=0, lw=0)
    ax.axhspan(-15, 0, color="#eef5fd", zorder=0, lw=0)
    ax.axhline(0, color=INK2, lw=1.2, zorder=2)
    morning = pick(pattern="uppeak")
    for here, name, color, mark in ((morning, "Morning", MORNING, "o"), (~morning, "Lunch and\nevening", REST, "s")):
        y = [diff[here & pick(load=v)].mean() for v in LOADS]
        ax.plot(x, y, color=color, lw=2.2, marker=mark, ms=6, mec="white", mew=0.8, zorder=3)
        ax.annotate(f"{name}  {number(y[-1])} %", (x[-1], y[-1]), (9, 0), textcoords="offset points", va="center",
                    fontsize=9)
    ax.text(51, 17.6, "DCS is faster", fontsize=9, color=NAME["DCS"], va="top")
    ax.text(51, -14.2, "Our method is faster", fontsize=9, color=NAME["ours"], va="bottom")
    ax.set(xlim=(49, 149), ylim=(-15, 19), xticks=x, yticks=(-10, 0, 10))
    ax.set_yticklabels(["\u221210 %", "0", "+10 %"])
    ax.set_xlabel(LOAD_LABEL)
    ax.set_ylabel("Time against DCS")
    ax.tick_params(length=0, labelsize=8.5)
    ax.spines[:].set_visible(False)
    fig.subplots_adjust(left=0.105, right=0.995, top=0.98, bottom=0.18)
    save(fig, "overview")


def weight_png():
    """The effect of the weight (load price in the code): the overloaded morning against everything else."""
    diff = difference(grid.table(grid.load_rows("search"), "RT900")[1])
    crowded = np.array([sc[2] == "uppeak" and sc[3] > 1 for sc in GRID])
    fig, ax = plt.subplots(figsize=(WIDTH, 2.6))
    x = np.arange(len(PRICES))
    ax.axhline(0, color=INK2, lw=1.2, zorder=2)
    for here, color, mark in ((crowded, MORNING, "o"), (~crowded, REST, "s")):
        ax.plot(x, diff[here].mean(axis=0), color=color, lw=2.2, marker=mark, ms=6, mec="white", mew=0.8, zorder=3)
    ax.text(5.15, 30, "Morning, load above 100 %", va="center", fontsize=9)
    ax.text(5.15, -11, "All other scenarios", va="center", fontsize=9)
    ax.text(-0.25, 1, "DCS", fontsize=8.5, color=INK2, va="bottom")
    chosen = PRICES.index(why.PRICE)
    ax.axvline(chosen, color="#c2c2c2", lw=1, dashes=(3, 3), zorder=1)
    ax.text(chosen - 0.08, 38, "chosen", ha="right", fontsize=8.5, color=INK2, va="top")
    ax.set(xticks=x, xticklabels=[f"{p:g}" for p in PRICES], xlim=(-0.3, len(PRICES) - 0.7), ylim=(-15, 40),
           yticks=(-10, 0, 10, 20, 30))
    ax.set_yticklabels([f"{number(v)} %" if v else "0" for v in (-10, 0, 10, 20, 30)])
    ax.set_xlabel("Weight")
    ax.set_ylabel("Time against DCS")
    plain(ax)
    ax.tick_params(labelsize=8.5)
    fig.subplots_adjust(left=0.105, right=0.985, top=0.98, bottom=0.19)
    save(fig, "weight")


def queue_png():
    """The overloaded morning in one building: how many people wait."""
    waiting = lessons.queue_table(lessons.load_rows("queue"), "waiting")
    minute, names = np.arange(0, 3601, lessons.STEP) / 60, list(why.RULES)
    fig, ax = plt.subplots(figsize=(WIDTH, 2.6))
    for name, mark, label in (("DCS", "s", "DCS"), ("limited", "^", "Ours, price limited"), ("ours", "o", "Our method")):
        y = waiting[names.index(name)]
        ax.plot(minute, y, color=COLORS[name], lw=2.2, marker=mark, markevery=2, ms=6, mec="white", mew=0.8, zorder=3)
        ax.annotate(f"{label}  {y[-1]:.0f}", (60, y[-1]), (9, 0), textcoords="offset points", va="center", fontsize=9)
    ax.set(xlim=(-1, 79), ylim=(-4, 185), xticks=(0, 15, 30, 45, 60), yticks=(0, 50, 100, 150))
    ax.set_xlabel("Minute")
    ax.set_ylabel("People waiting")
    plain(ax)
    ax.tick_params(labelsize=8.5)
    fig.subplots_adjust(left=0.085, right=0.995, top=0.98, bottom=0.19)
    save(fig, "queue")


def person(ax, x, y, name):
    """A small figure; the number says who it is."""
    ax.add_patch(plt.Circle((x, y + 0.88), 0.27, color=PEOPLE[name], zorder=6, lw=0))
    ax.add_patch(FancyBboxPatch((x - 0.21, y + 0.12), 0.42, 0.42, boxstyle="round,pad=0.06", color=PEOPLE[name], zorder=6, lw=0))
    ax.text(x, y + 0.31, name, color="white", fontsize=7.5, fontweight="bold", ha="center", va="center", zorder=7)


def example_png():
    """One real choice as a story: the question, and what follows from each answer."""
    people = {p["passenger"]: p for p in lessons.story()}
    first = lessons.EXAMPLE[2]
    p1, p2 = people[first], people[first + 1]
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 3.9))
    a, b, left, middle = 2.9, 5.7, 1.6, 4.45                 # the two shafts, and where people stand
    for ax in axes:
        for floor in range(12):
            ax.plot([0.7, 6.4], [floor, floor], color=LINE, lw=0.8, zorder=1)
        for floor, label in ((0, "lobby"), (4, "floor 4"), (9, "floor 9")):
            ax.text(0.5, floor + 0.45, label, ha="right", va="center", fontsize=7.5, color=INK2)
        for shaft in (a, b):
            ax.add_patch(plt.Rectangle((shaft - 0.6, 0), 1.2, 11, facecolor="#f1f3f6", edgecolor="none", zorder=0.5))
        ax.set(xlim=(-1.75, 6.85), ylim=(-4.6, 12.6))
        ax.set_aspect("equal")
        ax.axis("off")

    def car(ax, shaft, floor, name, gone=False):
        ax.add_patch(FancyBboxPatch((shaft - 0.42, floor + 0.09), 0.84, 0.82, boxstyle="round,pad=0.03", zorder=4, lw=1,
                                    facecolor="white" if gone else CAR, edgecolor="#aab1bc" if gone else CAR,
                                    linestyle=(0, (2, 2)) if gone else "-"))
        ax.text(shaft, floor + 0.48, name, ha="center", va="center", fontsize=9, fontweight="bold", zorder=5,
                color="#aab1bc" if gone else "white")

    def move(ax, shaft, start, stop):
        ax.annotate("", (shaft, stop), (shaft, start), zorder=3,
                    arrowprops=dict(arrowstyle="-|>", color=CAR, lw=1.8, shrinkA=0, shrinkB=0, mutation_scale=11))

    ask, dcs, ours = axes
    for ax, title, color in ((ask, "1. Passenger 1 calls", INK), (dcs, "2. DCS sends car B", NAME["DCS"]),
                             (ours, "3. Our method uses car A", NAME["ours"])):
        ax.text(2.55, 12.1, title, ha="center", va="center", fontsize=9.5, fontweight="bold", color=color)
    car(ask, a, 9, "A"), move(ask, a, 8.95, 5.1), car(ask, b, 0, "B"), person(ask, left, 4, "1")
    for y, text in ((-1.0, "Passenger 1 wants to go down."), (-2.0, "Car A stops on floor 4 anyway."),
                    (-3.0, "Car B is empty in the lobby.")):
        ask.text(2.55, y, text, ha="center", va="center", fontsize=8)
    car(dcs, a, 4, "A"), car(dcs, b, 0, "B", gone=True), move(dcs, b, 1.05, 3.95), car(dcs, b, 4, "B")
    person(dcs, middle, 4, "1"), person(dcs, middle, 0, "2")
    car(ours, a, 4, "A"), car(ours, b, 0, "B"), person(ours, left, 4, "1"), person(ours, middle, 0, "2")
    for ax, run in ((dcs, "B"), (ours, "A")):
        ax.text(2.55, -1.0, f"{p2['call']:.0f} s later, passenger 2 comes.", ha="center", va="center", fontsize=8)
        ax.text(2.55, -1.9, "Time from the call to the target floor:", ha="center", va="center", fontsize=7.5, color=INK2)
        for y, name, p in ((-3.0, "1", p1), (-4.1, "2", p2)):
            ax.text(-0.3, y, f"Passenger {name}", fontsize=8.5, va="center", color=PEOPLE[name], fontweight="bold")
            ax.text(5.4, y, f"{p['total_' + run]:.0f} s", fontsize=10.5, va="center", ha="right", fontweight="bold")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0, wspace=0.02)
    save(fig, "example")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    example_png()
    overview_png()
    weight_png()
    queue_png()
