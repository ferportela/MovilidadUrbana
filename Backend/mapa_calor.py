# TC2008B. Sistemas Multiagentes y Gráficas Computacionales
# Heat map of the traffic: how often each road cell has a bike during a run of
# the model, for the report.
#
# Run from Backend/:  python mapa_calor.py   (needs matplotlib)
# It writes the image to matrices/mapa_calor.png

import os

import matplotlib
matplotlib.use("Agg")       # only writes the file, does not open a window
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
import numpy as np

from traffic_base.model import CityModel
from traffic_base.agent import Bike

MAP_FILE = "2026_base.txt"
STEPS = 1000
SEED = 42

# One hue, from light (little traffic) to dark (a lot of traffic)
BLUES = LinearSegmentedColormap.from_list("blues", ["#cde2fb", "#6da7ec", "#2a78d6", "#184f95", "#0d366b"])


def count_traffic():
    """
    Runs the model and counts in how many steps each cell had a bike.
    The matrix is indexed [y][x], the same coordinates as the grid in mesa.
    """
    model = CityModel(MAP_FILE, SEED)
    counts = np.zeros((model.height, model.width))
    for _ in range(STEPS):
        model.step()
        for bike in model.agents_by_type.get(Bike, []):
            x, y = bike.cell.coordinate
            counts[y][x] += 1
    return model, counts


def main():
    model, counts = count_traffic()

    # Only the roads have a color; buildings and destinations are the background
    percent = np.full(counts.shape, np.nan)
    for x, y in model.directions:
        percent[y][x] = 100 * counts[y][x] / STEPS
    destinations = np.full(counts.shape, np.nan)
    for x, y in model.destinations:
        destinations[y][x] = 1

    fig, ax = plt.subplots(figsize=(8.5, 7.5))
    ax.set_facecolor("#f0efec")
    ax.imshow(destinations, origin="lower", cmap=ListedColormap(["#b5b3ac"]))
    image = ax.imshow(percent, origin="lower", cmap=BLUES, vmin=0)
    ax.scatter([x for x, y in model.lights], [y for x, y in model.lights], s=16,
               facecolor="white", edgecolor="#0b0b0b", linewidth=0.8, label="Semáforo")
    ax.scatter([], [], marker="s", s=50, color="#b5b3ac", label="Destino")
    ax.scatter([], [], marker="s", s=50, facecolor="#f0efec", edgecolor="#b5b3ac", label="Edificio")

    ax.set_title(f"Mapa de calor del tráfico de bicis\n{MAP_FILE}, {STEPS} steps, semilla {SEED}")
    ax.set_xlabel("x (columna)")
    ax.set_ylabel("y (renglón)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=3, frameon=False)
    fig.colorbar(image, ax=ax, shrink=0.8, label="% de steps con una bici en la celda")

    os.makedirs("matrices", exist_ok=True)
    path = os.path.join("matrices", "mapa_calor.png")
    fig.savefig(path, dpi=200, bbox_inches="tight")

    print(f"Imagen en {path}")
    print("Celdas con más tráfico (x, y):")
    for x, y in sorted(model.directions, key=lambda c: -counts[c[1]][c[0]])[:5]:
        print(f"  ({x}, {y}): {percent[y][x]:.1f}% de los steps" + (" (semáforo)" if (x, y) in model.lights else ""))
    print(f"Promedio de las calles: {np.nanmean(percent):.1f}%")


if __name__ == '__main__':
    main()
