"""Graphique des résultats pour la présentation. Lancer après benchmark.py : py benchmark_chart.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as Shape

RESULTS = Path(__file__).resolve().parent / "results"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = {"simple": ("#257de0", "Méthode simple"), "smartems": ("#f47230", "SmartEMS")}
PANELS = {"critical": "Patients critiques (niveau 5)", "level4": "Patients urgents (niveau 4)"}


def rounded_bar(ax, x, width, height, color, pixels=4):
    """Barre à base droite et sommet arrondi"""
    to_data = ax.transData.inverted()
    (x0, y0), (x1, y1) = to_data.transform([(0, 0), (pixels * ax.figure.dpi / 100,) * 2])
    rx, ry = x1 - x0, min(y1 - y0, height)
    r = x + width
    points = [(x, 0), (x, height - ry), (x, height), (x + rx, height),
              (r - rx, height), (r, height), (r, height - ry), (r, 0), (x, 0)]
    codes = [Shape.MOVETO, Shape.LINETO, Shape.CURVE3, Shape.CURVE3,
             Shape.LINETO, Shape.CURVE3, Shape.CURVE3, Shape.LINETO, Shape.CLOSEPOLY]
    ax.add_patch(PathPatch(Shape(points, codes), facecolor=color, linewidth=0, zorder=2))


def draw(results):
    fleets, info = results["fleets"], results["assumptions"]
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.75), dpi=160, sharey=True)
    fig.subplots_adjust(left=0.06, right=0.98, top=0.72, bottom=0.2, wspace=0.08)
    top = max(fleets[f][g][m]["mean"] for f in fleets for g in PANELS for m in SERIES)
    for ax, (group, title) in zip(axes, PANELS.items()):
        ax.set_xlim(-0.6, len(fleets) - 0.4)
        ax.set_ylim(0, top * 1.12)
        for i, fleet in enumerate(fleets):
            for x, (method, (color, _)) in zip((i - 0.172, i + 0.012), SERIES.items()):
                value = fleets[fleet][group][method]["mean"]
                rounded_bar(ax, x, 0.16, value, color)
                ax.text(x + 0.08, value + top * 0.015, f"{value:.1f}".replace(".", ","),
                        ha="center", va="bottom", fontsize=12, color=INK)
        ax.set_title(title, loc="left", fontsize=14, color=INK, fontweight="semibold", pad=10)
        ax.set_xticks(range(len(fleets)), [f"{f} ambulances" for f in fleets], fontsize=12, color=MUTED)
        ax.tick_params(length=0, colors=MUTED, labelsize=12)
        ax.yaxis.grid(True, color=GRID, linewidth=1)
        ax.set_axisbelow(True)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(GRID)

    fig.text(0.03, 0.935, "Quand les ambulances manquent, SmartEMS fait passer les plus urgents d'abord",
             fontsize=19, color=INK, fontweight="bold")
    fig.text(0.03, 0.89, "Délai moyen entre l'appel et l'arrivée de l'ambulance, en minutes (simulation)",
             fontsize=13, color=MUTED)
    handles = [plt.Rectangle((0, 0), 1, 1, color=color) for color, _ in SERIES.values()]
    fig.legend(handles, [name for _, name in SERIES.values()], loc="upper left",
               bbox_to_anchor=(0.022, 0.87), ncols=2, frameon=False, fontsize=12,
               labelcolor=INK, handlelength=1, handleheight=1)
    fig.text(0.03, 0.05,
             f"Simulation : {info['calls']} appels graves sur {info['days']} jours, {info['calls_per_hour']} par heure. "
             "Trafic, durées et bases supplémentaires supposés, pas des données du SAMU.\n"
             "Méthode simple : premier arrivé, premier servi, ambulance la plus proche à vol d'oiseau.",
             fontsize=10.5, color=MUTED, linespacing=1.5)
    fig.savefig(RESULTS / "benchmark.png", facecolor="white")


if __name__ == "__main__":
    draw(json.loads((RESULTS / "benchmark.json").read_text(encoding="utf-8")))
