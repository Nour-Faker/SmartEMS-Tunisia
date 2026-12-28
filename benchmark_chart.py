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
FLEET = "3"
SERIES = {
    "simple": ("#257de0", "Méthode\nsimple"),
    "smartems": ("#f47230", "SmartEMS\n(limite {limit} min)"),
    "strict": ("#00b894", "SmartEMS\nsans limite"),
}
PANELS = [
    ("critical", "mean", "Patients critiques (niveau 5)", "Délai moyen, en minutes"),
    ("level4", "p99", "Patients urgents (niveau 4)", "Délai dépassé par 1 patient sur 100, en minutes"),
]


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
    groups, info = results["fleets"][FLEET], results["assumptions"]
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.75), dpi=160)
    fig.subplots_adjust(left=0.06, right=0.98, top=0.7, bottom=0.22, wspace=0.14)
    for ax, (group, measure, title, subtitle) in zip(axes, PANELS, strict=True):
        values = [groups[group][m][measure] for m in SERIES]
        top = max(values)
        ax.set_xlim(-0.6, len(SERIES) - 0.4)
        ax.set_ylim(0, top * 1.15)
        for x, (value, (color, _)) in enumerate(zip(values, SERIES.values(), strict=True)):
            rounded_bar(ax, x - 0.08, 0.16, value, color)
            label = f"{value:.1f}".replace(".", ",") if measure == "mean" else f"{value:.0f}"
            ax.text(x, value + top * 0.02, label, ha="center", va="bottom", fontsize=14, color=INK,
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
        ax.set_title(title, loc="left", fontsize=14, color=INK, fontweight="semibold", pad=28)
        ax.text(0, 1.03, subtitle, transform=ax.transAxes, fontsize=11.5, color=MUTED)
        names = [name.format(limit=info["max_wait_minutes"]) for _, name in SERIES.values()]
        ax.set_xticks(range(len(SERIES)), names)
        ax.tick_params(length=0, colors=MUTED, labelsize=12)
        ax.yaxis.grid(True, color=GRID, linewidth=1)
        ax.set_axisbelow(True)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(GRID)

    fig.text(0.03, 0.93, "Aider les plus urgents sans oublier les autres : un compromis",
             fontsize=19, color=INK, fontweight="bold")
    fig.text(0.03, 0.88, "Délai entre l'appel et l'arrivée de l'ambulance, avec 3 ambulances (simulation)",
             fontsize=13, color=MUTED)
    fig.text(0.03, 0.045,
             f"Simulation : {info['calls']} appels graves sur {info['days']} jours, "
             f"{info['calls_per_hour']} par heure. "
             "Trafic et durées supposés, pas des données du SAMU.\n"
             "Méthode simple : premier arrivé, premier servi, ambulance la plus proche à vol d'oiseau. "
             f"Limite : après {info['max_wait_minutes']} min d'attente, priorité maximale.",
             fontsize=10.5, color=MUTED, linespacing=1.5)
    fig.savefig(RESULTS / "benchmark.png", facecolor="white")


if __name__ == "__main__":
    draw(json.loads((RESULTS / "benchmark.json").read_text(encoding="utf-8")))
