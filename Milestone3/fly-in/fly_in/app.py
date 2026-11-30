"""Application layer: parse -> plan -> simulate."""

from dataclasses import dataclass

from fly_in.errors import PathNotFoundError
from fly_in.models import Drone
from fly_in.parser import MapData, MapParser
from fly_in.pathfinding import DijkstraPathFinder
from fly_in.scheduler import Scheduler
from fly_in.simulation import Simulation, SimulationResult


@dataclass
class Solution:
    """Everything produced by a run."""

    data: MapData
    lower_bound: int
    result: SimulationResult


class FlyInApp:
    """Orchestrates the whole pipeline."""

    def __init__(self, time_budget: float = 5.0, seed: int = 42) -> None:
        """Configure the optimisation budget and the random seed."""
        self._time_budget = time_budget
        self._seed = seed

    def solve(self, map_path: str) -> Solution:
        """Solve a map file.

        Raises:
            FlyInError: On any invalid map, unreachable end or rule
                violation.
        """
        data = MapParser().parse(map_path)
        finder = DijkstraPathFinder()
        if finder.find_path(data.graph, data.start, data.end) is None:
            raise PathNotFoundError(
                f"no path from '{data.start.name}' to '{data.end.name}' "
                "(blocked zones or missing connections)"
            )
        scheduler = Scheduler(
            data.graph, data.start, data.end, data.nb_drones, finder,
            self._time_budget, self._seed,
        )
        plans = scheduler.schedule()
        drones = [
            Drone(i + 1, data.start.name, list(plan))
            for i, plan in enumerate(plans)
        ]
        result = Simulation(data.graph, drones).run()
        return Solution(data, scheduler.lower_bound(), result)
