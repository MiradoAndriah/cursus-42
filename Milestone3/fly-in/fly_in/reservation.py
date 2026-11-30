"""Space-time reservation table (zone and link occupancy per turn)."""

from collections.abc import Sequence

from fly_in.graph import Graph
from fly_in.models import Connection, Move, Zone


class ReservationTable:
    """Tracks how many drones occupy each zone / link at each turn.

    Zone occupancy at turn t means "present in the zone at the end of
    turn t". Turn 0 is the initial state. Start and end zones are
    unlimited, so they are never tracked.
    """

    def __init__(self, graph: Graph) -> None:
        """Create an empty table bound to a graph."""
        self._graph = graph
        self._zone_use: dict[tuple[str, int], int] = {}
        self._link_use: dict[tuple[frozenset[str], int], int] = {}

    def zone_has_room(self, zone: Zone, turn: int) -> bool:
        """Return True if one more drone fits in the zone at turn."""
        cap = zone.capacity
        if cap is None:
            return True
        return self._zone_use.get((zone.name, turn), 0) < cap

    def link_has_room(self, conn: Connection, turns: range) -> bool:
        """Return True if the link has spare capacity for all turns."""
        for turn in turns:
            used = self._link_use.get((conn.key, turn), 0)
            if used >= conn.max_link_capacity:
                return False
        return True

    def reserve_plan(self, plan: Sequence[Move], start: str) -> None:
        """Reserve every zone slot and link slot used by a drone plan."""
        zone_name = start
        present_from = 0
        for move in plan:
            zone = self._graph.get_zone(zone_name)
            if zone.capacity is not None:
                for turn in range(present_from, move.depart_turn):
                    key = (zone_name, turn)
                    self._zone_use[key] = self._zone_use.get(key, 0) + 1
            conn = self._graph.find_connection(move.src, move.dst)
            if conn is not None:
                for turn in move.link_turns():
                    lkey = (conn.key, turn)
                    self._link_use[lkey] = self._link_use.get(lkey, 0) + 1
            zone_name = move.dst
            present_from = move.arrival_turn
