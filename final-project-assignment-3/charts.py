"""Charts for the paper. Every value is read from the results files of the official run."""
import csv
from collections import defaultdict
from pathlib import Path
from string import Template
from textwrap import fill

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                              # noqa: E402
import numpy as np                                           # noqa: E402
import plotly.graph_objects as go                            # noqa: E402
from matplotlib.colors import LinearSegmentedColormap        # noqa: E402
from matplotlib.lines import Line2D                          # noqa: E402
from matplotlib.patches import Patch                         # noqa: E402
from plotly.offline import get_plotlyjs                    # noqa: E402
from plotly.subplots import make_subplots                    # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection      # noqa: E402

from bench import BUILDINGS                                  # noqa: E402

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
OUT = ROOT / "charts"

LOADS = [0.5, 0.7, 0.85, 1.0, 1.15, 1.3]
FLOORS = {b.name: b.floors for b in BUILDINGS}
PATTERNS = {"uppeak": "Morning (up-peak)", "downpeak": "Evening (down-peak)"}
METHODS = {"ours": "Our method", "zoning": "Dynamic Zoning"}
COLORS = {"ours": "#257de0", "zoning": "#f47230"}
LINES = {"ours": "#0e3d7e", "zoning": "#9a3c0c"}      # darker step of the same colour
# printed under the chart, in the image and in the HTML version
NOTES = [
    ("How to read", "Lower is better. Each dot is the mean of 20 runs. Where one surface covers the other, "
                    "the upper one is the slower method.\nThe surfaces only join the dots with straight lines; "
                    "nothing was measured between them."),
    ("RT900", "Mean time in seconds from the call to the arrival at the target floor. "
              "A passenger who needs more than 900 s counts as 900 s."),
    ("Load", "Arriving passengers as a percentage of the calculated up-peak capacity of the building's cars."),
    ("Buildings", "They differ in more than floors: " + ", ".join(
        f"{b.name} has {b.cars} cars for {b.cap} people each" for b in BUILDINGS)
        + ". The speeds differ too."),
]
PAPER_WIDTH = 6.7       # inches, the width of the text on an A4 page with 20 mm margins
INK, INK2, GRID = "#191919", "#666666", "#e7e7e7"

plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9,
                     "text.color": INK, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2})


def means(file, column):
    """Mean over the 20 repetitions: {(building, pattern, load, method): value}."""
    values = defaultdict(list)
    with open(RESULTS / file, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            values[r["building"], r["pattern"], float(r["load"]), r["method"]].append(float(r[column]))
    assert all(len(v) == 20 for v in values.values())
    return {k: sum(v) / len(v) for k, v in values.items()}


def grid(data, pattern, method):
    """RT900 as a table: one row per building, one column per load."""
    return np.array([[data[b, pattern, load, method] for load in LOADS] for b in FLOORS])


def patches(z, steps=40):
    """The surface as small polygons, straight lines between the measured points."""
    x, y = np.array(LOADS) * 100, np.array(list(FLOORS.values()))
    xs = np.unique(np.concatenate([np.linspace(a, b, steps + 1) for a, b in zip(x, x[1:])]))
    ys = np.unique(np.concatenate([np.linspace(a, b, steps + 1) for a, b in zip(y, y[1:])]))
    rows = np.array([np.interp(xs, x, row) for row in z])
    fine = np.array([np.interp(ys, y, col) for col in rows.T]).T
    return [[(xs[i], ys[j], fine[j, i]), (xs[i + 1], ys[j], fine[j, i + 1]),
             (xs[i + 1], ys[j + 1], fine[j + 1, i + 1]), (xs[i], ys[j + 1], fine[j + 1, i])]
            for j in range(len(ys) - 1) for i in range(len(xs) - 1)]


def write_notes(fig, notes, top):
    """The explanation under a chart, one paragraph for each term."""
    for name, text in notes:
        fig.text(0.06, top, name, fontsize=9, fontweight="bold", va="top")
        fig.text(0.15, top, text, fontsize=9, color=INK2, va="top", linespacing=1.35)
        top -= 0.222 / fig.get_figheight() * (1 + text.count("\n"))


def surface_png(data, file, paper=False):
    """paper: see heatmap_png; one panel above the other, so that each gets the full width."""
    fig = plt.figure(figsize=(PAPER_WIDTH, 7.6) if paper else (11, 6), facecolor="white")
    x, y = np.array(LOADS) * 100, list(FLOORS.values())
    for n, (pattern, title) in enumerate(PATTERNS.items(), 1):
        ax = fig.add_subplot(*((2, 1) if paper else (1, 2)), n, projection="3d", computed_zorder=False)
        # one collection for both methods, so that crossing surfaces hide each other correctly
        polygons, colors = [], []
        for method in METHODS:
            part = patches(grid(data, pattern, method))
            polygons += part
            colors += [COLORS[method]] * len(part)
        ax.add_collection3d(Poly3DCollection(polygons, facecolors=colors, edgecolors=colors,
                                             linewidths=0.3))
        for method in METHODS:
            z = grid(data, pattern, method)
            for row, floors in zip(z, y):
                ax.plot(x, [floors] * len(x), row, color=LINES[method], lw=1.3, marker="o", ms=4,
                        mec="white", mew=0.6, zorder=10, clip_on=False)
        ax.set(xlim=(50, 130), ylim=(10, 24), zlim=(0, 360), xticks=x, yticks=y,
               yticklabels=[f"{b}, {f}" for b, f in FLOORS.items()],
               xlabel="Load (% of capacity)", ylabel="Building, floors", zlabel="RT900 (s)")
        ax.set_title(title, color=INK, fontsize=11, y=0.97)
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.pane.set_facecolor("white")
            axis._axinfo["grid"].update(color=GRID, linewidth=0.6)
            axis.line.set_color("#c2c2c2")
        ax.view_init(elev=22, azim=-125)
        ax.set_box_aspect((1.2, 1, 0.9), zoom=1.0)
    fig.legend(handles=[Patch(color=COLORS[m], label=METHODS[m]) for m in METHODS],
               loc="center", bbox_to_anchor=(0.5, 0.015 if paper else 0.235), ncols=2, frameon=False)
    if paper:
        fig.subplots_adjust(left=0.02, right=0.98, top=1.0, bottom=0.04, hspace=0.02)
    else:
        write_notes(fig, NOTES, top=0.19)
        fig.subplots_adjust(left=0.02, right=0.97, top=1.0, bottom=0.24, wspace=0.05)
    fig.savefig(OUT / file, dpi=300 if paper else 200)
    plt.close(fig)


def difference(data, building, pattern, load):
    """Our method against Zoning in percent, below 0 our method is faster."""
    return 100 * (data[building, pattern, load, "ours"] / data[building, pattern, load, "zoning"] - 1)


def surface_html(data):
    x = [load * 100 for load in LOADS]
    fig = make_subplots(1, 2, specs=[[{"type": "scene"}] * 2], subplot_titles=list(PATTERNS.values()),
                        horizontal_spacing=0.02)
    for col, pattern in enumerate(PATTERNS, 1):
        for method, name in METHODS.items():
            z = grid(data, pattern, method)
            fig.add_trace(go.Surface(
                x=x, y=list(FLOORS.values()), z=z, showscale=False, hoverinfo="skip",
                colorscale=[[0, COLORS[method]], [1, COLORS[method]]], name=name, legendgroup=method,
                lighting=dict(ambient=0.85, diffuse=0.25, specular=0),
                contours=dict(x_highlight=False, y_highlight=False, z_highlight=False)), 1, col)
            for (building, floors), row in zip(FLOORS.items(), z):
                text = [f"<b>{building}, {floors} floors, load {load * 100:.0f} %</b><br>"
                        + "<br>".join(f"{METHODS[m]}: {data[building, pattern, load, m]:.1f} s" for m in METHODS)
                        + f"<br>Difference: {difference(data, building, pattern, load):+.1f} %"
                        for load in LOADS]
                fig.add_trace(go.Scatter3d(
                    x=x, y=[floors] * len(x), z=row, mode="lines+markers", name=name, legendgroup=method,
                    hovertext=text, hoverinfo="text",
                    line=dict(color=LINES[method], width=4), marker=dict(color=COLORS[method], size=5,
                    line=dict(color="white", width=1))), 1, col)
    axis = dict(gridcolor=GRID, backgroundcolor="white", color=INK2, showspikes=False)
    fig.update_scenes(
        xaxis=dict(axis, title="Load (% of capacity)", tickvals=x),
        yaxis=dict(axis, title="Building, floors", tickvals=list(FLOORS.values()),
                   ticktext=[f"{b}, {f}" for b, f in FLOORS.items()]),
        zaxis=dict(axis, title="RT900 (s)", range=[0, 360], tickvals=[100, 200, 300]),
        dragmode=False, aspectratio=dict(x=1.2, y=1, z=0.9))
    fig.update_layout(margin=dict(l=0, r=0, t=40, b=0), paper_bgcolor="white",
                      font=dict(family="system-ui, Segoe UI, sans-serif", color=INK),
                      hoverlabel=dict(bgcolor="white", font_color=INK), showlegend=False)
    rows = "\n".join(
        f"<tr><td>{title}</td><td>{b}, {f} floors</td><td>{load * 100:.0f} %</td>"
        f"<td>{data[b, p, load, 'ours']:.1f}</td><td>{data[b, p, load, 'zoning']:.1f}</td>"
        f"<td>{difference(data, b, p, load):+.1f} %</td></tr>"
        for p, title in PATTERNS.items() for b, f in FLOORS.items() for load in LOADS)
    notes = "".join(f"<dt>{name}</dt><dd>{text}</dd>" for name, text in NOTES)
    buttons = "\n  ".join(f'<button data-show="{m}" aria-pressed="false" disabled>'
                          f'<span class="key" style="background:{COLORS[m]}"></span>{name} only</button>'
                          for m, name in METHODS.items())
    # the plotly library is stored inside the page, so it also works offline
    page = Template((ROOT / "charts-page.html").read_text(encoding="utf-8")).substitute(
        buttons=buttons, notes=notes, rows=rows, figure=fig.to_json(), library=get_plotlyjs())
    (OUT / "rt900-surface.html").write_text(page, encoding="utf-8")


def heatmap_png(data, file, paper=False):
    """paper: drawn at the width of the text on an A4 page, without the notes (the caption explains it)."""
    limit = 40      # percent; larger differences get the same, strongest colour
    colors = LinearSegmentedColormap.from_list("difference", ["#1757ac", "#84b9f3", "#efefef", "#f9b590", "#b8480f"])
    fig, axes = plt.subplots(1, 2, figsize=(PAPER_WIDTH, 2.45) if paper else (11, 4.1), facecolor="white")
    for ax, (pattern, title) in zip(axes, PATTERNS.items()):
        z = np.array([[difference(data, b, pattern, load) for load in LOADS] for b in FLOORS])
        # white lines between the cells
        image = ax.pcolormesh(z, cmap=colors, vmin=-limit, vmax=limit, edgecolors="white", linewidth=2)
        for (row, col), value in np.ndenumerate(z):
            ax.text(col + 0.5, row + 0.5, f"{value:+.1f}".replace("-", "\u2212"), ha="center", va="center",
                    fontsize=8 if paper else 10, color="white" if abs(value) > 0.78 * limit else INK)
        ax.set_title(f"{title}\n", color=INK, fontsize=11)
        name = "ours" if paper else "our method"
        ax.text(0.5, 1.03, f"mean {z.mean():+.1f} %, {name} faster in {(z < 0).sum()} of {z.size}"
                .replace("-", "\u2212"), transform=ax.transAxes, ha="center", color=INK2)
        ax.set(xticks=np.arange(len(LOADS)) + 0.5, xticklabels=[f"{load * 100:.0f}" for load in LOADS],
               yticks=np.arange(len(FLOORS)) + 0.5, yticklabels=[f"{b}, {f}" for b, f in FLOORS.items()],
               xlabel="Load (% of capacity)")
        ax.invert_yaxis()
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
    axes[0].set_ylabel("Building, floors")
    bottom, height = (0.19, 0.61) if paper else (0.4, 0.44)
    fig.subplots_adjust(left=0.1 if paper else 0.075, right=0.89, top=bottom + height, bottom=bottom,
                        wspace=0.22 if paper else 0.14)
    bar = fig.colorbar(image, cax=fig.add_axes([0.905 if paper else 0.915, bottom, 0.013, height]), extend="both", ticks=[-40, -20, 0, 20, 40])
    bar.set_ticklabels(["\u221240 %\nor less", "\u221220 %", "0", "+20 %", "+40 %\nor more"])
    bar.outline.set_visible(False)
    bar.ax.tick_params(length=0)
    how = ("How to read", "Each cell is the difference in RT900 in percent, our method against Dynamic Zoning, from the "
                          "means of 20 runs.\nBlue, below 0: our method is faster. Orange, above 0: Dynamic Zoning is "
                          f"faster. Beyond {limit} % the colour no longer changes; read the number.")
    if not paper:
        write_notes(fig, [how] + [n for n in NOTES if n[0] in ("RT900", "Load")], top=0.24)
    fig.savefig(OUT / file, dpi=300 if paper else 200)
    plt.close(fig)


def cause_png(names, file, paper=False):
    """Why our method loses in the morning: one row per building, one step of the explanation per column.
    paper: see heatmap_png."""
    steps = [("up_stops", "1. More target floors per departure", "Floors", 1),
             ("cycle", "2. Longer round trips", "Seconds", 0),
             ("carried", "3. Fewer people taken from the lobby", "People per 5 minutes", 0)]
    data = {column: means("official-diagnosis.csv", column) for column in ["arriving"] + [s[0] for s in steps]}
    x = [load * 100 for load in LOADS]
    below = 0.85 if paper else 1.75         # inches for the legend and, outside the paper, the notes
    height = (2.35 if paper else 2.45) * len(names) + below
    fig, axes = plt.subplots(len(names), 3, figsize=(PAPER_WIDTH if paper else 11, height), facecolor="white", squeeze=False)
    for n, (row, name) in enumerate(zip(axes, names)):
        for ax, (column, title, unit, digits) in zip(row, steps):
            ends = {}
            for method in METHODS:
                y = [data[column][name, "uppeak", load, method] for load in LOADS]
                ax.plot(x, y, color=COLORS[method], lw=2, marker="o", ms=6, mec="white", mew=1, zorder=3)
                ends[f"{y[-1]:.{digits}f}"] = y[-1]
            if column == "carried":
                y = [data["arriving"][name, "uppeak", load, "ours"] for load in LOADS]
                ax.plot(x, y, color=INK, lw=1.2, dashes=(5, 3), zorder=4)
                ends[f"{y[-1]:.{digits}f}"] = y[-1]
            ax.set_ylim(0, 1.08 * max(ends.values()))
            place = np.inf
            for text, value in sorted(ends.items(), key=lambda e: -e[1]):       # equal values get one label
                place = min(value, place - 0.1 * ax.get_ylim()[1])              # keep close labels apart
                ax.annotate(text, (x[-1], place), (8, 0), textcoords="offset points", va="center")
            ax.set(xticks=x, xlim=(47, 140))
            ax.set_ylabel(unit)
            ax.yaxis.grid(color=GRID, lw=0.8)
            ax.set_axisbelow(True)
            ax.tick_params(length=0)
            ax.spines[["top", "right", "left"]].set_visible(False)
            ax.spines["bottom"].set_color("#c2c2c2")
            if n == 0:
                ax.set_title(fill(title, 24) if paper else title, color=INK, fontsize=9.5 if paper else 10.5,
                             loc="left", pad=8 if paper else 22)
            if n == len(names) - 1:
                ax.set_xlabel("Load (% of capacity)")
        if not paper:                       # there the caption names the building
            row[0].text(0, 1.05, f"{name}, {FLOORS[name]} floors", transform=row[0].transAxes, color=INK2)
    left, right, wspace = (0.07, 0.955, 0.42) if paper else (0.06, 0.985, 0.22)
    fig.subplots_adjust(left=left, right=right, top=1 - 0.55 / height, bottom=below / height,
                        wspace=wspace, hspace=0.35)
    fig.legend(handles=[Line2D([], [], color=COLORS[m], lw=2, marker="o", ms=6, mec="white", label=METHODS[m])
                        for m in METHODS]
               + [Line2D([], [], color=INK, lw=1.2, dashes=(5, 3), label="People arriving in the lobby (column 3)")],
               loc="center", bbox_to_anchor=(0.5, (0.17 if paper else 1.12) / height), ncols=3, frameon=False, handlelength=2.6)
    if not paper:
        write_notes(fig, [
            ("How to read", "Morning traffic only, means of 20 runs. More target floors make the round trip longer, and "
                            "full cars then take fewer people.\nWhere the solid line stays below the dashed one, the "
                            "queue in the lobby keeps growing."),
            ("Target floors", "Different floors chosen by the people who board in the lobby, per departure of a car."),
            ("Round trip", "Time from one lobby departure of a car to its next one.")], top=0.88 / height)
    fig.savefig(OUT / file, dpi=300 if paper else 200)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    rt900 = means("official.csv", "RT900")
    surface_png(rt900, "rt900-surface.png")
    surface_png(rt900, "rt900-surface-paper.png", paper=True)
    surface_html(rt900)
    heatmap_png(rt900, "rt900-difference.png")
    heatmap_png(rt900, "rt900-difference-paper.png", paper=True)
    cause_png(["B2"], "uppeak-cause-b2.png")
    cause_png(["B2"], "uppeak-cause-b2-paper.png", paper=True)
    cause_png(list(FLOORS), "uppeak-cause-all.png")
    for key in [("B2", "uppeak", 1.3), ("B1", "uppeak", 1.3), ("B3", "downpeak", 1.3)]:
        print(*key, {m: round(rt900[*key, m], 1) for m in METHODS})
