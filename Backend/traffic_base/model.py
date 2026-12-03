from mesa import Model
from mesa.discrete_space import OrthogonalMooreGrid
from .agent import *
import heapq
import json
import os

# city_files/ is next to this package, so the model works from any directory
CITY_FILES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "city_files")

DIRECTIONS = {"Right": (1, 0), "Left": (-1, 0), "Up": (0, 1), "Down": (0, -1)}
# New bikes are added every SPAWN_EVERY steps
SPAWN_EVERY = 10
# Extra cost for every bike already in a cell, when planning a route.
# With 0 the bikes take the shortest route; higher = they avoid traffic more.
CONGESTION_WEIGHT = 4
# A diagonal step (lane change) costs more than two straight steps: this way the
# bikes do not zigzag between lanes or cut corners, and only go diagonally
# when the map forces them to or to go around a stuck bike.
DIAGONAL_COST = 2.5


class CityModel(Model):
    """
    Creates a model based on a city map.

    Args:
        map_file: Map file inside city_files/
        seed: Random seed for the model
        spawn_every: New bikes are added every this many steps
    """

    def __init__(self, map_file="2026_base.txt", seed=42, spawn_every=SPAWN_EVERY):

        super().__init__(seed=seed)

        # Load the map dictionary. The dictionary maps the characters in the map file to the corresponding agent.
        dataDictionary = json.load(open(os.path.join(CITY_FILES, "mapDictionary.json")))

        self.spawn_every = spawn_every
        self.traffic_lights = []
        self.destinations = []
        self.directions = {}      # (x, y) -> (dx, dy) for roads and traffic lights
        self.lights = {}          # (x, y) -> Traffic_Light
        self.moved = set()        # (from, to) of the bikes that moved this step

        # Metrics for the report
        self.spawned = 0
        self.arrived = 0
        self.total_trip_steps = 0
        self.total_wait_steps = 0

        # Load the map file. The map file is a text file where each character represents an agent.
        with open(os.path.join(CITY_FILES, map_file)) as baseFile:
            # Unlike trafficBase, the '\n' is not counted as a column
            lines = [line.rstrip("\n") for line in baseFile.readlines()]
            self.width = len(lines[0])
            self.height = len(lines)

            self.grid = OrthogonalMooreGrid(
                [self.width, self.height], capacity=100, torus=False
            )

            # Goes through each character in the map file and creates the corresponding agent.
            for r, row in enumerate(lines):
                for c, col in enumerate(row):

                    cell = self.grid[(c, self.height - r - 1)]

                    if col in ["v", "^", ">", "<"]:
                        agent = Road(self, cell, dataDictionary[col])
                        self.directions[cell.coordinate] = DIRECTIONS[dataDictionary[col]]

                    elif col in ["S", "s"]:
                        agent = Traffic_Light(
                            self,
                            cell,
                            False if col == "S" else True,
                            int(dataDictionary[col]),
                        )
                        self.traffic_lights.append(agent)
                        self.lights[cell.coordinate] = agent

                    elif col == "#":
                        agent = Obstacle(self, cell)

                    elif col == "D":
                        agent = Destination(self, cell)
                        self.destinations.append(cell.coordinate)

        self._infer_light_directions()

        # Bikes start at the four corners of the map (the ones that are roads)
        self.spawn_points = [p for p in [(0, 0), (self.width - 1, 0), (0, self.height - 1),
                                         (self.width - 1, self.height - 1)] if p in self.directions]
        self.running = True
        self.spawn()

    def _infer_light_directions(self):
        """
        The map does not say the direction of the road under a traffic light:
        it is taken from the road that goes into or out of that cell.
        """
        for _ in range(4):
            for pos, light in self.lights.items():
                if light.direction:
                    continue
                for d in DIRECTIONS.values():
                    before = self.directions.get((pos[0] - d[0], pos[1] - d[1]))
                    after = self.directions.get((pos[0] + d[0], pos[1] + d[1]))
                    if before == d or after == d:
                        light.direction = d
                        self.directions[pos] = d
                        break
        for pos, light in self.lights.items():
            if not light.direction:
                light.direction = (1, 0)
                self.directions[pos] = (1, 0)

    def light_at(self, pos):
        """Traffic light at pos, or None."""
        return self.lights.get(pos)

    def has_bike(self, cell):
        """Whether there is a bike in the cell."""
        return any(isinstance(a, Bike) for a in cell.agents)

    def bikes_at(self, pos):
        """Number of bikes at pos."""
        return sum(isinstance(a, Bike) for a in self.grid[pos].agents)

    def moves(self, pos, goal):
        """
        Every cell of the map is one lane with one direction. From a road a bike
        can go forward or diagonally forward (lane change or turn), and the move
        never goes against the lane it enters: a diagonal into a lane that
        flows the other way is not allowed.
        The destination can be entered from any side.
        """
        d = self.directions.get(pos)
        if d is None:
            return []
        x, y = pos
        q = (-d[1], d[0])
        out = []
        for n in [(x + d[0], y + d[1]), (x + d[0] + q[0], y + d[1] + q[1]),
                  (x + d[0] - q[0], y + d[1] - q[1])]:
            nd = self.directions.get(n)
            if nd is not None and (n[0] - x) * nd[0] + (n[1] - y) * nd[1] >= 0:
                out.append(n)
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            if (x + dx, y + dy) == goal:
                out.append(goal)
        return out

    def route(self, start, goal, avoid=None):
        """
        Dijkstra: each step costs 1 (DIAGONAL_COST for a lane change) plus
        CONGESTION_WEIGHT for every bike already in that cell, so the bikes
        prefer roads with less traffic.
        `avoid` is a blocked cell that cannot be used.
        """
        dist = {start: 0}
        prev = {}
        heap = [(0, start)]
        while heap:
            cost, pos = heapq.heappop(heap)
            if pos == goal:
                path = []
                while pos != start:
                    path.append(pos)
                    pos = prev[pos]
                return path[::-1]
            if cost > dist[pos]:
                continue
            for n in self.moves(pos, goal):
                if n == avoid:
                    continue
                step = DIAGONAL_COST if n[0] != pos[0] and n[1] != pos[1] else 1
                c = cost + step + CONGESTION_WEIGHT * self.bikes_at(n)
                if c < dist.get(n, float("inf")):
                    dist[n] = c
                    prev[n] = pos
                    heapq.heappush(heap, (c, n))
        return None

    def spawn(self):
        """
        Adds a bike in every free corner. If no corner is free, no more
        bikes can be added and the simulation stops.
        """
        added = 0
        for pos in self.spawn_points:
            cell = self.grid[pos]
            if self.has_bike(cell):
                continue
            goals = list(self.destinations)
            self.random.shuffle(goals)
            for goal in goals:
                if self.route(pos, goal):
                    Bike(self, cell, goal)
                    self.spawned += 1
                    added += 1
                    break
        if added == 0:
            self.running = False

    def num_bikes(self):
        """Number of bikes in the environment."""
        return len(self.agents_by_type[Bike]) if Bike in self.agents_by_type else 0

    def record_arrival(self, bike):
        """Adds the trip of a bike that arrived to the metrics."""
        self.arrived += 1
        self.total_trip_steps += self.steps - bike.spawn_step
        self.total_wait_steps += bike.wait_steps

    def stats(self):
        """Metrics of the model, for /getStats."""
        return {
            "step": self.steps,
            "running": self.running,
            "bikes": self.num_bikes(),
            "spawned": self.spawned,
            "arrived": self.arrived,
            "avgTripSteps": self.total_trip_steps / self.arrived if self.arrived else 0,
            "avgWaitSteps": self.total_wait_steps / self.arrived if self.arrived else 0,
        }

    def step(self):
        """
        Advance the model by one step.
        First the traffic lights change, then the bikes move (in random
        order), and every spawn_every steps new bikes are added.
        """
        if not self.running:
            return
        self.moved = set()
        for light in self.traffic_lights:
            light.step()
        if Bike in self.agents_by_type:
            self.agents_by_type[Bike].shuffle_do("step")
        if self.steps % self.spawn_every == 0:
            self.spawn()
