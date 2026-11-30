"""Static shortest-path algorithms (no graph library)."""

import heapq
import itertools
from abc import ABC, abstractmethod

from fly_in.graph import Graph
from fly_in.models import Zone, ZoneType


class PathFinder(ABC):
    """Abstract strategy for static (capacity-free) shortest paths."""

    @abstractmethod
    def find_path(
        self, graph: Graph, source: Zone, target: Zone
    ) -> list[str] | None:
        """Return the cheapest path (zone names) or None if unreachable."""

    @abstractmethod
    def distances_to(self, graph: Graph, target: Zone) -> dict[str, int]:
        """Return, for each zone, the minimal turns needed to reach target.

        Unreachable zones are absent from the result.
        """


class DijkstraPathFinder(PathFinder):
    """Dijkstra with a binary heap.

    The cost of a move is the turn cost of the destination zone (restricted
    = 2). Among paths of equal cost, the one crossing the most priority
    zones is preferred.
    """

    def find_path(
        self, graph: Graph, source: Zone, target: Zone
    ) -> list[str] | None:
        """Run Dijkstra from source; see PathFinder.find_path."""
        counter = itertools.count()
        heap: list[tuple[int, int, int, str]] = [
            (0, 0, next(counter), source.name)
        ]
        best: dict[str, tuple[int, int]] = {source.name: (0, 0)}
        previous: dict[str, str] = {}
        while heap:
            cost, neg_prio, _, name = heapq.heappop(heap)
            if (cost, neg_prio) > best[name]:
                continue  # stale heap entry
            if name == target.name:
                break
            for zone, _conn in graph.neighbors(name):
                new_cost = cost + zone.zone_type.cost
                new_prio = neg_prio
                if zone.zone_type is ZoneType.PRIORITY:
                    new_prio -= 1
                known = best.get(zone.name)
                if known is None or (new_cost, new_prio) < known:
                    best[zone.name] = (new_cost, new_prio)
                    previous[zone.name] = name
                    heapq.heappush(
                        heap, (new_cost, new_prio, next(counter), zone.name)
                    )
        if target.name not in best:
            return None
        path = [target.name]
        while path[-1] != source.name:
            path.append(previous[path[-1]])
        path.reverse()
        return path

    def distances_to(self, graph: Graph, target: Zone) -> dict[str, int]:
        """Run Dijkstra backwards from target."""
        dist: dict[str, int] = {target.name: 0}
        heap: list[tuple[int, str]] = [(0, target.name)]
        while heap:
            d, name = heapq.heappop(heap)
            if d > dist[name]:
                continue
            # Moving INTO `name` costs name's entry cost, whoever moves.
            step = graph.get_zone(name).zone_type.cost
            for zone, _conn in graph.neighbors(name):
                new_d = d + step
                if zone.name not in dist or new_d < dist[zone.name]:
                    dist[zone.name] = new_d
                    heapq.heappush(heap, (new_d, zone.name))
        return dist
