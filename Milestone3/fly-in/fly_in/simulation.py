"""Simulation engine: applies plans turn by turn and validates all rules.

The engine does not trust the scheduler. It re-checks every rule on the
real graph: adjacency, blocked zones, movement cost, zone capacity and
connection capacity.
"""

from dataclasses import dataclass, field

from fly_in.errors import SimulationError
from fly_in.graph import Graph
from fly_in.models import LINK_HELD_DURING_TRANSIT, Drone, Move


@dataclass
class Snapshot:
    """State of the world at the end of a turn."""

    turn: int
    zone_drones: dict[str, list[int]]
    in_flight: dict[int, str]
    delivered: int


@dataclass
class SimulationResult:
    """Output and metrics of a finished simulation."""

    lines: list[str] = field(default_factory=list)
    snapshots: list[Snapshot] = field(default_factory=list)
    arrival_turns: dict[int, int] = field(default_factory=dict)
    total_path_cost: int = 0
    total_movements: int = 0

    @property
    def total_turns(self) -> int:
        """Return the number of simulated turns."""
        return len(self.lines)

    @property
    def avg_turns_per_drone(self) -> float:
        """Return the average delivery turn per drone."""
        if not self.arrival_turns:
            return 0.0
        return sum(self.arrival_turns.values()) / len(self.arrival_turns)

    @property
    def avg_movements_per_turn(self) -> float:
        """Return the average number of drones reported per turn."""
        if not self.lines:
            return 0.0
        return self.total_movements / len(self.lines)


class Simulation:
    """Runs the drones until all of them are delivered."""

    def __init__(self, graph: Graph, drones: list[Drone]) -> None:
        """Store the world and the drones (each with its plan)."""
        self._graph = graph
        self._drones = drones

    def run(self) -> SimulationResult:
        """Run until every drone is delivered.

        Returns:
            The turn lines (e.g. 'D1-roof1 D2-corridorA') and metrics.

        Raises:
            SimulationError: If a rule is violated or a drone never
                reaches the end zone.
        """
        result = SimulationResult()
        horizon = max(
            (d.plan[-1].arrival_turn for d in self._drones if d.plan),
            default=0,
        )
        turn = 0
        while not all(d.delivered for d in self._drones):
            turn += 1
            if turn > horizon:
                stuck = [d.label for d in self._drones if not d.delivered]
                raise SimulationError(
                    f"drones never reach the end zone: {', '.join(stuck)}"
                )
            tokens = self._step(turn, result)
            result.lines.append(" ".join(tokens))
            result.total_movements += len(tokens)
            result.snapshots.append(self._snapshot(turn))
        return result

    def _step(self, turn: int, result: SimulationResult) -> list[str]:
        """Play one turn and return the movement tokens."""
        tokens: list[str] = []
        link_use: dict[frozenset[str], int] = {}
        for drone in self._drones:
            if drone.delivered:
                continue
            token = self._advance(drone, turn, link_use, result)
            if token is not None:
                tokens.append(token)
        self._check_links(turn, link_use)
        self._check_zones(turn)
        return tokens

    def _advance(
        self,
        drone: Drone,
        turn: int,
        link_use: dict[frozenset[str], int],
        result: SimulationResult,
    ) -> str | None:
        """Move one drone for this turn; return its output token."""
        flying = drone.in_flight
        if flying is not None:  # second turn of a restricted move
            if LINK_HELD_DURING_TRANSIT:
                self._count_link(flying, link_use)
            drone.in_flight = None
            self._arrive(drone, flying, turn, result)
            return f"{drone.label}-{flying.dst}"
        move = drone.peek_move()
        if move is None or move.depart_turn > turn:
            return None  # waiting
        if move.depart_turn < turn:
            raise SimulationError(
                f"turn {turn}: {drone.label} missed its planned departure"
            )
        self._check_move(drone, move, turn)
        drone.pop_move()
        self._count_link(move, link_use)
        result.total_path_cost += move.duration
        if move.duration == 1:
            self._arrive(drone, move, turn, result)
            return f"{drone.label}-{move.dst}"
        drone.in_flight = move
        return f"{drone.label}-{move.src}-{move.dst}"

    def _arrive(
        self, drone: Drone, move: Move, turn: int, result: SimulationResult
    ) -> None:
        """Put a drone in its destination (delivered if it is the end)."""
        drone.position = move.dst
        if self._graph.get_zone(move.dst).is_end:
            drone.delivered = True
            result.arrival_turns[drone.drone_id] = turn

    def _check_move(self, drone: Drone, move: Move, turn: int) -> None:
        """Validate adjacency, blocked zones and movement cost."""
        where = f"turn {turn}: {drone.label}"
        if move.src != drone.position:
            raise SimulationError(
                f"{where} is in '{drone.position}', not '{move.src}'"
            )
        if self._graph.find_connection(move.src, move.dst) is None:
            raise SimulationError(
                f"{where} uses a missing connection "
                f"'{move.src}-{move.dst}'"
            )
        dest = self._graph.get_zone(move.dst)
        if dest.is_blocked:
            raise SimulationError(f"{where} enters blocked zone '{dest.name}'")
        if move.duration != dest.zone_type.cost:
            raise SimulationError(
                f"{where} wrong duration {move.duration} toward "
                f"'{dest.name}' (expected {dest.zone_type.cost})"
            )

    def _count_link(
        self, move: Move, link_use: dict[frozenset[str], int]
    ) -> None:
        """Count a drone on a connection for the current turn."""
        key = frozenset((move.src, move.dst))
        link_use[key] = link_use.get(key, 0) + 1

    def _check_links(
        self, turn: int, link_use: dict[frozenset[str], int]
    ) -> None:
        """Raise if a connection carries too many drones this turn."""
        for key, used in link_use.items():
            a, b = sorted(key)
            conn = self._graph.find_connection(a, b)
            if conn is not None and used > conn.max_link_capacity:
                raise SimulationError(
                    f"turn {turn}: connection '{a}-{b}' over capacity "
                    f"({used}/{conn.max_link_capacity})"
                )

    def _check_zones(self, turn: int) -> None:
        """Raise if a zone holds more drones than its capacity."""
        counts: dict[str, int] = {}
        for drone in self._drones:
            if drone.delivered or drone.in_flight is not None:
                continue
            counts[drone.position] = counts.get(drone.position, 0) + 1
        for name, count in counts.items():
            cap = self._graph.get_zone(name).capacity
            if cap is not None and count > cap:
                raise SimulationError(
                    f"turn {turn}: zone '{name}' over capacity "
                    f"({count}/{cap})"
                )

    def _snapshot(self, turn: int) -> Snapshot:
        """Capture the positions of all drones."""
        zone_drones: dict[str, list[int]] = {}
        in_flight: dict[int, str] = {}
        delivered = 0
        for drone in self._drones:
            if drone.delivered:
                delivered += 1
            elif drone.in_flight is not None:
                move = drone.in_flight
                in_flight[drone.drone_id] = f"{move.src}-{move.dst}"
            else:
                zone_drones.setdefault(drone.position, []).append(
                    drone.drone_id)
        return Snapshot(turn, zone_drones, in_flight, delivered)
