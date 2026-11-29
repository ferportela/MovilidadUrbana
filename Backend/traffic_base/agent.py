from mesa.discrete_space import CellAgent, FixedAgent

# If a bike has been stuck for this many steps (not because of a red light),
# it looks for another route that avoids the blocked cell.
PATIENCE = 3

class Bike(CellAgent):
    """
    Agent that rides from a starting point to a destination.
    It replaces the Car agent of trafficBase.

    Subsumption architecture (from highest to lowest priority):
      1. If it already arrived at its destination, it is removed.
      2. If the next cell is a red or amber traffic light, it waits.
      3. If the next cell is occupied, or another bike already crossed its
         diagonal this step, it waits; if it gets stuck, it looks for
         another route that avoids the congestion.
      4. Otherwise, it moves one step along its route.
    """
    def __init__(self, model, cell, destination):
        """
        Creates a new bike.
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
            destination: (x, y) of the destination it has to reach
        """
        super().__init__(model)
        self.cell = cell
        self.destination = destination
        self.path = model.route(cell.coordinate, destination)
        self.waited = 0
        self.arrived = False
        self.spawn_step = model.steps
        self.wait_steps = 0          # for the metrics
        # State of the agent in its last step, for the transition matrix:
        # "avanza", "semaforo" (waits at a light), "bloqueada" (waits for another bike), "llego"
        self.state = None

    def step(self):
        """
        Goes through the layers in order; the first one that applies decides the action
        """
        # 1. Arrived in the previous step: remove it from the environment
        if self.arrived:
            self.model.record_arrival(self)
            self.remove()
            return

        if not self.path:
            self.path = self.model.route(self.cell.coordinate, self.destination)
            if not self.path:
                self.wait()
                self.state = "bloqueada"
                return

        nxt = self.path[0]
        target = self.model.grid[nxt]

        # 2. Traffic light: respected when entering a traffic light cell, unless the
        # bike is already on a light of the same lane direction (crossing on green)
        light = self.model.light_at(nxt)
        here = self.model.light_at(self.cell.coordinate)
        if light is not None and (here is None or here.direction != light.direction) \
                and light.display_state() != "green":
            self.wait()
            self.waited = 0      # waiting at a red light is not being stuck
            self.state = "semaforo"
            return

        # 3. Occupied cell: wait and, if stuck, look for another route
        if self.model.has_bike(target) or self.crosses_bike(nxt):
            self.wait()
            self.state = "bloqueada"
            if self.waited >= PATIENCE:
                alt = self.model.route(self.cell.coordinate, self.destination, avoid=nxt)
                if alt:
                    self.path = alt
                self.waited = 0
            return

        # 4. Move
        self.model.moved.add((self.cell.coordinate, nxt))
        self.cell = target
        self.path.pop(0)
        self.waited = 0
        self.state = "avanza"
        if nxt == self.destination:
            self.arrived = True
            self.state = "llego"

    def crosses_bike(self, nxt):
        """
        Whether moving diagonally to nxt would cross a bike that already moved
        along the other diagonal of the same square this step.
        """
        x, y = self.cell.coordinate
        if nxt[0] == x or nxt[1] == y:
            return False
        a, b = (x, nxt[1]), (nxt[0], y)
        return (a, b) in self.model.moved or (b, a) in self.model.moved

    def wait(self):
        """
        Stays in the same cell this step
        """
        self.waited += 1
        self.wait_steps += 1

class Traffic_Light(FixedAgent):
    """
    Traffic light. Where the traffic lights are in the grid.
    """
    def __init__(self, model, cell, state = False, timeToChange = 10):
        """
        Creates a new Traffic light.
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
            state: Whether the traffic light is green or red
            timeToChange: After how many step should the traffic light change color
        """
        super().__init__(model)
        self.cell = cell
        self.state = state
        self.timeToChange = timeToChange
        self.direction = None    # (dx, dy) of the road below it; inferred by the model

    def step(self):
        """
        To change the state (green or red) of the traffic light in case you consider the time to change of each traffic light.
        """
        if self.model.steps % self.timeToChange == 0:
            self.state = not self.state

    def display_state(self):
        """
        The last step before turning red is shown as amber.
        """
        if self.state and (self.model.steps + 1) % self.timeToChange == 0:
            return "amber"
        return "green" if self.state else "red"

class Destination(FixedAgent):
    """
    Destination agent. Where each bike should go (a bike parking).
    """
    def __init__(self, model, cell):
        """
        Creates a new destination agent
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
        """
        super().__init__(model)
        self.cell = cell

class Obstacle(FixedAgent):
    """
    Obstacle agent. Just to add obstacles to the grid.
    """
    def __init__(self, model, cell):
        """
        Creates a new obstacle.

        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
        """
        super().__init__(model)
        self.cell = cell

class Road(FixedAgent):
    """
    Road agent. Determines where the bikes can move, and in which direction.
    """
    def __init__(self, model, cell, direction= "Left"):
        """
        Creates a new road.
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
        """
        super().__init__(model)
        self.cell = cell
        self.direction = direction
