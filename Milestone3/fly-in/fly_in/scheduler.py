"""Turn scheduling: space-time planning of every drone.

Each drone is planned one after the other with an earliest-arrival search
in the *time-expanded graph* (state = (zone, turn)). Plans already made
are stored in a ReservationTable, so later drones automatically avoid
capacity conflicts and wait when needed. Because every plan is fully
reserved in advance, deadlocks are impossible.

The cost model only breaks ties between paths with the same arrival turn
(prefer priority zones, avoid waiting in zones that hold capacity). Several
cost models are tried within a time budget and the best schedule is kept.
"""

import math
import random
import time
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field

from fly_in.errors import PathNotFoundError
from fly_in.graph import Graph
from fly_in.models import Move, Zone, ZoneType
from fly_in.pathfinding import PathFinder
from fly_in.reservation import ReservationTable


@dataclass(frozen=True)
class CostModel:
    """Secondary costs used to break ties between equal arrival turns."""

    wait_penalty: float = 1.0
    move_penalty: float = 0.0
    priority_bonus: float = 0.1
    noise: Mapping[str, float] = field(default_factory=dict)


@dataclass
class _Node:
    """Best known way to reach a (zone, turn) state."""

    cost: float
    prev_zone: str | None
    prev_turn: int


class SpaceTimePlanner:
    """Earliest-arrival search for ONE drone in the time-expanded graph."""

    def __init__(
        self,
        graph: Graph,
        start: Zone,
        end: Zone,
        remaining: dict[str, int],
    ) -> None:
        """Bind the planner to a graph.

        Args:
            graph: The zone network.
            start: Start zone.
            end: End zone.
            remaining: Static minimal turns from each zone to the end.
        """
        self._graph = graph
        self._start = start
        self._end = end
        self._remaining = remaining

    def plan(
        self, table: ReservationTable, model: CostModel, limit: int
    ) -> list[Move]:
        """Return the moves of the earliest-arriving feasible plan.

        Args:
            table: Reservations of the drones already planned.
            model: Tie-breaking costs.
            limit: Latest turn considered (search horizon).

        Raises:
            PathNotFoundError: If no plan exists within the horizon.
        """
        layers: dict[int, dict[str, _Node]] = defaultdict(dict)
        layers[0][self._start.name] = _Node(0.0, None, 0)
        for turn in range(limit + 1):
            layer = layers.get(turn)
            if not layer:
                continue
            if self._end.name in layer:
                return self._backtrack(layers, turn)
            for name, node in list(layer.items()):
                self._expand(layers, table, model, limit, turn, name, node)
        raise PathNotFoundError("no feasible schedule found for a drone")

    def _expand(
        self,
        layers: dict[int, dict[str, _Node]],
        table: ReservationTable,
        model: CostModel,
        limit: int,
        turn: int,
        name: str,
        node: _Node,
    ) -> None:
        """Push every state reachable from (name, turn)."""
        zone = self._graph.get_zone(name)
        # Wait one turn in place.
        if turn + 1 + self._remaining[name] <= limit and \
                table.zone_has_room(zone, turn + 1):
            penalty = 0.0 if zone.is_start else model.wait_penalty
            self._relax(layers, turn + 1, name, node.cost + penalty,
                        name, turn)
        # Move to a neighbour.
        for nb, conn in self._graph.neighbors(name):
            if nb.name not in self._remaining:
                continue
            duration = nb.zone_type.cost
            arrive = turn + duration
            if arrive + self._remaining[nb.name] > limit:
                continue
            turns = Move(turn + 1, name, nb.name, duration).link_turns()
            if not table.link_has_room(conn, turns):
                continue
            if not table.zone_has_room(nb, arrive):
                continue
            cost = node.cost + model.move_penalty
            cost += model.noise.get(nb.name, 0.0)
            if nb.zone_type is ZoneType.PRIORITY:
                cost -= model.priority_bonus
            self._relax(layers, arrive, nb.name, cost, name, turn)

    @staticmethod
    def _relax(
        layers: dict[int, dict[str, _Node]],
        turn: int,
        name: str,
        cost: float,
        prev_zone: str,
        prev_turn: int,
    ) -> None:
        """Keep the cheapest way to reach a state."""
        known = layers[turn].get(name)
        if known is None or cost < known.cost:
            layers[turn][name] = _Node(cost, prev_zone, prev_turn)

    def _backtrack(
        self, layers: dict[int, dict[str, _Node]], turn: int
    ) -> list[Move]:
        """Rebuild the move list from the final state."""
        moves: list[Move] = []
        name = self._end.name
        while True:
            node = layers[turn][name]
            if node.prev_zone is None:
                break
            if node.prev_zone != name:  # a move (otherwise: a wait)
                moves.append(Move(node.prev_turn + 1, node.prev_zone, name,
                                  turn - node.prev_turn))
            name, turn = node.prev_zone, node.prev_turn
        moves.reverse()
        return moves


class Scheduler:
    """Plans all drones and keeps the best of several cost models."""

    def __init__(
        self,
        graph: Graph,
        start: Zone,
        end: Zone,
        nb_drones: int,
        finder: PathFinder,
        time_budget: float = 5.0,
        seed: int = 42,
    ) -> None:
        """Prepare the scheduler.

        Args:
            graph: The zone network.
            start: Start zone.
            end: End zone.
            nb_drones: Number of drones to route.
            finder: Static pathfinder (distances used as a heuristic).
            time_budget: Seconds allowed for the extra optimisation runs.
            seed: Seed of the random cost models (reproducible output).

        Raises:
            PathNotFoundError: If the end is unreachable from the start.
        """
        self._graph = graph
        self._start = start
        self._end = end
        self._nb_drones = nb_drones
        self._budget = time_budget
        self._rng = random.Random(seed)
        self._remaining = finder.distances_to(graph, end)
        if start.name not in self._remaining:
            raise PathNotFoundError(
                f"no path from '{start.name}' to '{end.name}'"
            )
        self._planner = SpaceTimePlanner(graph, start, end, self._remaining)

    def lower_bound(self) -> int:
        """Return a proven lower bound on the number of turns.

        At most ``out_cap`` drones can leave the start per turn, and the
        last one still needs the shortest path duration.
        """
        out_cap = 0
        for nb, conn in self._graph.neighbors(self._start.name):
            if nb.name not in self._remaining:
                continue
            cap = nb.capacity
            out_cap += conn.max_link_capacity if cap is None else min(
                conn.max_link_capacity, cap)
        waves = math.ceil(self._nb_drones / max(out_cap, 1))
        return waves - 1 + self._remaining[self._start.name]

    def schedule(self) -> list[list[Move]]:
        """Return one move list per drone (index = drone id - 1)."""
        began = time.monotonic()
        best = self._build(CostModel())
        best_score = self._score(best)
        floor = self.lower_bound()
        last_run = time.monotonic() - began
        candidates = iter(self._candidate_models())
        while best_score[0] > floor:
            if time.monotonic() - began + last_run > self._budget:
                break
            model = next(candidates, None)
            if model is None:
                break
            run_start = time.monotonic()
            plans = self._build(model)
            last_run = time.monotonic() - run_start
            score = self._score(plans)
            if score < best_score:
                best, best_score = plans, score
        return best

    def _candidate_models(self) -> list[CostModel]:
        """Return fixed then random cost models to try."""
        models = [
            CostModel(1.0, 0.0, 0.0),
            CostModel(0.0, 0.0, 0.5),
            CostModel(2.0, 0.01, 0.5),
            CostModel(0.1, 0.2, 0.0),
        ]
        names = list(self._graph.zones)
        for _ in range(300):
            scale = self._rng.choice([0.05, 0.5, 2.0])
            noise = {n: self._rng.random() * scale for n in names}
            models.append(CostModel(
                self._rng.choice([0.0, 0.5, 1.0, 2.0]),
                self._rng.choice([0.0, 0.01, 0.2]),
                self._rng.choice([0.0, 0.1, 0.5]),
                noise,
            ))
        return models

    def _build(self, model: CostModel) -> list[list[Move]]:
        """Plan every drone one after the other with one cost model."""
        table = ReservationTable(self._graph)
        plans: list[list[Move]] = []
        makespan = 0
        for _ in range(self._nb_drones):
            # Always feasible: wait at start until everyone has arrived,
            # then follow the static shortest path.
            limit = makespan + self._remaining[self._start.name]
            plan = self._planner.plan(table, model, limit)
            table.reserve_plan(plan, self._start.name)
            plans.append(plan)
            makespan = max(makespan, plan[-1].arrival_turn)
        return plans

    @staticmethod
    def _score(plans: list[list[Move]]) -> tuple[int, int, int]:
        """Score a schedule (lower is better): turns, sum, total cost."""
        arrivals = [plan[-1].arrival_turn for plan in plans]
        cost = sum(m.duration for plan in plans for m in plan)
        return (max(arrivals), sum(arrivals), cost)
