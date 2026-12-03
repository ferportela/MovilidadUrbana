# TC2008B. Sistemas Multiagentes y Gráficas Computacionales
# Builds the transition, probability and adjacency matrices of the agents
# from a run of the model, for the report (characteristics of the environment).
#
# Run from Backend/:  python matrices.py
# It prints the matrices as markdown tables, and writes the adjacency matrix
# of the road network to matrices/adyacencia_calles.csv

import os

from traffic_base.model import CityModel
from traffic_base.agent import Bike

MAP_FILE = "2026_base.txt"
STEPS = 1000
SEED = 42

# States of the agents (the same names the agents use)
BIKE_STATES = ["avanza", "semaforo", "bloqueada", "llego"]
LIGHT_STATES = ["green", "amber", "red"]

# What has to happen for a bike to end up in each state in its next step
# (layers 2, 3 and 4 of its architecture). The condition only depends on the
# state it goes to, not on the one it comes from.
BIKE_CONDITIONS = {
    "avanza": "siguiente celda libre y sin semáforo en rojo/ámbar",
    "semaforo": "siguiente celda es un semáforo en rojo o ámbar",
    "bloqueada": "siguiente celda ocupada (a los 3 steps recalcula la ruta)",
    "llego": "siguiente celda es su destino y está libre",
}
# Which type of agent perceives or acts on which, from the code of agent.py
AGENT_TYPES = ["Bike", "Traffic_Light", "Road", "Obstacle", "Destination"]
AGENT_ADJACENCY = [
    [1, 1, 1, 0, 1],    # Bike: has_bike / crosses_bike, light_at, directions, destination
    [0, 0, 0, 0, 0],    # Traffic_Light: only its own timer
    [0, 0, 0, 0, 0],    # Road
    [0, 0, 0, 0, 0],    # Obstacle
    [0, 0, 0, 0, 0],    # Destination
]
LIGHT_CONDITIONS = {
    ("green", "green"): "no han pasado timeToChange − 1 steps",
    ("green", "amber"): "último step antes de cambiar",
    ("amber", "red"): "pasaron timeToChange steps",
    ("red", "red"): "no han pasado timeToChange steps",
    ("red", "green"): "pasaron timeToChange steps",
}


def count_transitions():
    """
    Runs the model and counts, for each bike and each traffic light, how many
    times it went from one state to another between two consecutive steps.
    """
    model = CityModel(MAP_FILE, SEED)
    bikes = [[0] * len(BIKE_STATES) for _ in BIKE_STATES]
    lights = {}     # timeToChange -> counts
    previousBikes = {}
    previousLights = {l.unique_id: l.display_state() for l in model.traffic_lights}

    for _ in range(STEPS):
        model.step()

        currentBikes = {b.unique_id: b.state for b in model.agents_by_type.get(Bike, []) if b.state}
        for id, state in currentBikes.items():
            if id in previousBikes:
                bikes[BIKE_STATES.index(previousBikes[id])][BIKE_STATES.index(state)] += 1
        # A bike that arrived is removed in its next step: "llego" is absorbing
        for id, state in previousBikes.items():
            if id not in currentBikes and state == "llego":
                bikes[BIKE_STATES.index("llego")][BIKE_STATES.index("llego")] += 1
        previousBikes = currentBikes

        for light in model.traffic_lights:
            counts = lights.setdefault(light.timeToChange, [[0] * 3 for _ in LIGHT_STATES])
            state = light.display_state()
            counts[LIGHT_STATES.index(previousLights[light.unique_id])][LIGHT_STATES.index(state)] += 1
            previousLights[light.unique_id] = state

    return model, bikes, lights


def probabilities(counts):
    """Divides each row by its total, so every row adds up to 1."""
    return [[c / sum(row) if sum(row) else 0 for c in row] for row in counts]


def table(title, states, cell):
    """Markdown table with one row and one column per state."""
    lines = [f"**{title}**", "", "| desde \\ hacia | " + " | ".join(states) + " |",
             "|---" * (len(states) + 1) + "|"]
    for i, s in enumerate(states):
        lines.append(f"| **{s}** | " + " | ".join(cell(i, j) for j in range(len(states))) + " |")
    return "\n".join(lines) + "\n"


def road_adjacency(model):
    """
    Adjacency matrix of the road network: A[i][j] = 1 if a bike can go from
    cell i to cell j in one step (forward or lane change, model.moves).
    """
    cells = sorted(model.directions)
    index = {c: i for i, c in enumerate(cells)}
    matrix = [[0] * len(cells) for _ in cells]
    for c in cells:
        for n in model.moves(c, None):
            matrix[index[c]][index[n]] = 1
    return cells, matrix


def main():
    model, bikes, lights = count_transitions()

    # Bike
    p = probabilities(bikes)
    print("## Agente Bike\n")
    print(table("Matriz de transiciones (condición para pasar de un estado a otro)", BIKE_STATES,
                lambda i, j: "—" if not bikes[i][j]
                else "se quita del ambiente (absorbente)" if BIKE_STATES[i] == "llego"
                else BIKE_CONDITIONS[BIKE_STATES[j]]))
    print(table(f"Matriz de probabilidad (estimada en {STEPS} steps, mapa {MAP_FILE}, semilla {SEED})",
                BIKE_STATES, lambda i, j: f"{p[i][j]:.3f}"))
    print(table("Matriz de adyacencia (1 = la transición existe)", BIKE_STATES,
                lambda i, j: "1" if bikes[i][j] else "0"))
    print("Transiciones contadas: " + ", ".join(
        f"{s} {sum(bikes[i])}" for i, s in enumerate(BIKE_STATES)) + "\n")

    # Traffic lights: one matrix per timeToChange
    for period, counts in sorted(lights.items()):
        p = probabilities(counts)
        print(f"## Agente Traffic_Light (timeToChange = {period})\n")
        print(table("Matriz de transiciones", LIGHT_STATES,
                    lambda i, j: LIGHT_CONDITIONS.get((LIGHT_STATES[i], LIGHT_STATES[j]), "—")))
        print(table("Matriz de probabilidad (estimada)", LIGHT_STATES, lambda i, j: f"{p[i][j]:.3f}"))
        print(f"Teórica: verde→verde {(period - 2) / (period - 1):.3f}, verde→ámbar {1 / (period - 1):.3f}, "
              f"ámbar→rojo 1, rojo→rojo {(period - 1) / period:.3f}, rojo→verde {1 / period:.3f}\n")
        print(table("Matriz de adyacencia", LIGHT_STATES, lambda i, j: "1" if counts[i][j] else "0"))

    # Agents: which type of agent perceives or acts on which (1 = yes)
    print("## Adyacencia entre agentes\n")
    print(table("Matriz de adyacencia entre tipos de agente (renglón percibe o actúa sobre columna)",
                AGENT_TYPES, lambda i, j: str(AGENT_ADJACENCY[i][j])))
    print("Bike percibe otras Bike (no entra a una celda ocupada ni cruza su diagonal), el "
          "Traffic_Light de la siguiente celda, el sentido de cada Road y su Destination. "
          "Los Obstacle no son parte de la red de calles, así que nunca los percibe: sus rutas "
          "solo pasan por calles. Traffic_Light solo cambia con el tiempo; Road, Obstacle y "
          "Destination son fijos.\n")

    # Road network
    cells, matrix = road_adjacency(model)
    edges = sum(map(sum, matrix))
    os.makedirs("matrices", exist_ok=True)
    with open(os.path.join("matrices", "adyacencia_calles.csv"), "w") as f:
        f.write("celda," + ",".join(f"{x}_{y}" for x, y in cells) + "\n")
        for (x, y), row in zip(cells, matrix):
            f.write(f"{x}_{y}," + ",".join(map(str, row)) + "\n")
    print("## Red de calles\n")
    print(f"Matriz de adyacencia de {len(cells)} × {len(cells)} celdas de calle y semáforo, "
          f"con {edges} conexiones (promedio {edges / len(cells):.2f} salidas por celda). "
          "Está en `matrices/adyacencia_calles.csv`.\n")


if __name__ == '__main__':
    main()
