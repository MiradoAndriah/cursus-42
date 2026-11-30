"""Graph structure (adjacency list), written without any graph library."""

from fly_in.models import Connection, Zone


class Graph:
    """Undirected graph of zones linked by connections."""

    def __init__(self) -> None:
        """Create an empty graph."""
        self._zones: dict[str, Zone] = {}
        self._adjacency: dict[str, list[Connection]] = {}
        self._connections: dict[frozenset[str], Connection] = {}

    @property
    def zones(self) -> dict[str, Zone]:
        """Return all zones by name (insertion order)."""
        return self._zones

    @property
    def connections(self) -> list[Connection]:
        """Return all connections."""
        return list(self._connections.values())

    def has_zone(self, name: str) -> bool:
        """Return True if a zone with this name exists."""
        return name in self._zones

    def get_zone(self, name: str) -> Zone:
        """Return a zone by name (KeyError if unknown)."""
        return self._zones[name]

    def add_zone(self, zone: Zone) -> None:
        """Add a zone to the graph.

        Raises:
            ValueError: If the zone name already exists.
        """
        if zone.name in self._zones:
            raise ValueError(f"duplicate zone name '{zone.name}'")
        self._zones[zone.name] = zone
        self._adjacency[zone.name] = []

    def add_connection(self, connection: Connection) -> None:
        """Add a bidirectional connection.

        Raises:
            ValueError: If a zone is unknown or the link is a duplicate.
        """
        for name in (connection.zone_a, connection.zone_b):
            if name not in self._zones:
                raise ValueError(f"unknown zone '{name}'")
        if connection.key in self._connections:
            raise ValueError(
                f"duplicate connection "
                f"'{connection.zone_a}-{connection.zone_b}'"
            )
        self._connections[connection.key] = connection
        self._adjacency[connection.zone_a].append(connection)
        self._adjacency[connection.zone_b].append(connection)

    def find_connection(self, a: str, b: str) -> Connection | None:
        """Return the connection between two zones, or None."""
        return self._connections.get(frozenset((a, b)))

    def neighbors(self, name: str) -> list[tuple[Zone, Connection]]:
        """Return the enterable (non blocked) neighbours of a zone."""
        result: list[tuple[Zone, Connection]] = []
        for conn in self._adjacency[name]:
            other = conn.zone_b if conn.zone_a == name else conn.zone_a
            zone = self._zones[other]
            if not zone.is_blocked:
                result.append((zone, conn))
        return result
