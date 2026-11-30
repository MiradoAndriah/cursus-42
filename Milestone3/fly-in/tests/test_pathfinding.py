"""Tests for the static pathfinder."""

from fly_in.parser import MapParser
from fly_in.pathfinding import DijkstraPathFinder


def build(lines: list[str]) -> tuple[object, ...]:
    """Parse lines and return (data,)."""
    return (MapParser().parse_lines(lines),)


def test_restricted_costs_two() -> None:
    """A restricted zone makes the short route more expensive."""
    data = MapParser().parse_lines([
        "nb_drones: 1", "start_hub: s 0 0", "hub: r 1 0 [zone=restricted]",
        "hub: a 1 1", "hub: b 2 1", "end_hub: e 3 0",
        "connection: s-r", "connection: r-e",
        "connection: s-a", "connection: a-b", "connection: b-e",
    ])
    finder = DijkstraPathFinder()
    path = finder.find_path(data.graph, data.start, data.end)
    assert path == ["s", "r", "e"]  # cost 2+1 = 3 ties with 3 moves
    dist = finder.distances_to(data.graph, data.end)
    assert dist["s"] == 3 and dist["e"] == 0 and dist["r"] == 1


def test_blocked_is_avoided_and_unreachable() -> None:
    """Blocked zones are never crossed."""
    data = MapParser().parse_lines([
        "nb_drones: 1", "start_hub: s 0 0", "hub: x 1 0 [zone=blocked]",
        "end_hub: e 2 0", "connection: s-x", "connection: x-e",
    ])
    finder = DijkstraPathFinder()
    assert finder.find_path(data.graph, data.start, data.end) is None
    assert "s" not in finder.distances_to(data.graph, data.end)


def test_priority_preferred_on_tie() -> None:
    """Between equal costs, the priority route wins."""
    data = MapParser().parse_lines([
        "nb_drones: 1", "start_hub: s 0 0", "hub: n 1 0",
        "hub: p 1 1 [zone=priority]", "end_hub: e 2 0",
        "connection: s-n", "connection: n-e",
        "connection: s-p", "connection: p-e",
    ])
    path = DijkstraPathFinder().find_path(data.graph, data.start, data.end)
    assert path == ["s", "p", "e"]
