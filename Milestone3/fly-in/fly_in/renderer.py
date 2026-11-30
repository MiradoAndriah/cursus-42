"""Colored terminal rendering of the map, the turns and the metrics."""

from fly_in.graph import Graph
from fly_in.models import Zone
from fly_in.simulation import SimulationResult, Snapshot

RESET = "\033[0m"
COLOR_CODES: dict[str, str] = {
    "black": "30", "red": "31", "green": "32", "yellow": "33",
    "blue": "34", "magenta": "35", "cyan": "36", "white": "37",
    "gray": "90", "grey": "90", "orange": "38;5;208",
    "purple": "38;5;93", "pink": "38;5;213", "brown": "38;5;94",
    "gold": "38;5;220", "lime": "38;5;118", "maroon": "38;5;88",
    "violet": "38;5;135", "teal": "38;5;30", "navy": "38;5;18",
    "crimson": "38;5;161",
}


class Renderer:
    """Builds human friendly (optionally colored) text."""

    def __init__(self, graph: Graph, use_color: bool = True) -> None:
        """Bind the renderer to a graph.

        Args:
            graph: The zone network (zone colors come from it).
            use_color: Emit ANSI escape codes when True.
        """
        self._graph = graph
        self._use_color = use_color

    def paint(self, text: str, color: str | None) -> str:
        """Wrap text in an ANSI color (unknown color -> plain text)."""
        if not self._use_color or color is None:
            return text
        code = COLOR_CODES.get(color.lower())
        if code is None:
            return text
        return f"\033[{code}m{text}{RESET}"

    def render_line(self, line: str) -> str:
        """Color each movement of a turn line by its destination zone."""
        painted: list[str] = []
        for token in line.split():
            dest = token.rsplit("-", 1)[-1]
            zone = self._graph.zones.get(dest)
            painted.append(self.paint(token, zone.color if zone else None))
        return " ".join(painted)

    def render_map(self) -> str:
        """Return a legend of every zone and connection."""
        rows = ["Zones:"]
        for zone in self._graph.zones.values():
            rows.append("  " + self._zone_row(zone))
        rows.append("Connections:")
        for conn in self._graph.connections:
            rows.append(
                f"  {conn.zone_a} <-> {conn.zone_b} "
                f"(capacity {conn.max_link_capacity})"
            )
        return "\n".join(rows)

    def _zone_row(self, zone: Zone) -> str:
        """Describe one zone on one line."""
        role = "START" if zone.is_start else "END" if zone.is_end else ""
        cap = "inf" if zone.capacity is None else str(zone.capacity)
        name = self.paint(zone.name.ljust(14), zone.color)
        return (f"{name} ({zone.x:>3},{zone.y:>3}) "
                f"{zone.zone_type.value:<10} cap={cap:<3} {role}")

    def render_snapshot(self, snap: Snapshot, nb_drones: int) -> str:
        """Return the state of every zone at the end of a turn."""
        rows = [f"--- end of turn {snap.turn} "
                f"({snap.delivered}/{nb_drones} delivered) ---"]
        for zone in self._graph.zones.values():
            ids = snap.zone_drones.get(zone.name, [])
            if zone.is_end or (not ids and not zone.is_start):
                if not zone.is_end and zone.is_blocked:
                    rows.append(f"  {zone.name.ljust(14)} ####")
                continue
            drones = " ".join(f"D{i}" for i in ids)
            cap = "inf" if zone.capacity is None else str(zone.capacity)
            name = self.paint(zone.name.ljust(14), zone.color)
            rows.append(f"  {name} {len(ids)}/{cap:<3} {drones}")
        for drone_id, conn in sorted(snap.in_flight.items()):
            rows.append(f"  in flight: D{drone_id} on {conn}")
        return "\n".join(rows)

    def render_summary(
        self, result: SimulationResult, nb_drones: int, bound: int
    ) -> str:
        """Return the final metrics."""
        return (
            f"Total turns: {result.total_turns} "
            f"(proven lower bound: {bound})\n"
            f"Drones: {nb_drones} | avg turns/drone: "
            f"{result.avg_turns_per_drone:.2f} | avg drones moved/turn: "
            f"{result.avg_movements_per_turn:.2f} | total path cost: "
            f"{result.total_path_cost}"
        )
