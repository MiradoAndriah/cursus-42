"""Shared test helpers, including an independent output checker."""

from pathlib import Path

from fly_in.models import LINK_HELD_DURING_TRANSIT
from fly_in.parser import MapData


def write_map(tmp_path: Path, text: str) -> str:
    """Write a map file and return its path."""
    path = tmp_path / "map.txt"
    path.write_text(text, encoding="utf-8")
    return str(path)


def check_output(data: MapData, lines: list[str]) -> int:
    """Replay an output and assert that every rule is respected.

    This re-implements the rules from the textual output only (it does not
    use the scheduler nor the simulation engine).

    Returns:
        The number of turns.
    """
    graph = data.graph
    position = {i: data.start.name for i in range(1, data.nb_drones + 1)}
    flight: dict[int, tuple[str, str]] = {}
    delivered: set[int] = set()
    for turn, line in enumerate(lines, start=1):
        link_use: dict[frozenset[str], int] = {}
        seen: set[int] = set()
        for token in line.split():
            label, _, rest = token.partition("-")
            assert label.startswith("D"), token
            drone = int(label[1:])
            assert drone in position and drone not in delivered, token
            assert drone not in seen, f"{label} twice in turn {turn}"
            seen.add(drone)
            if drone in flight:  # landing
                src, dst = flight.pop(drone)
                assert rest == dst, f"{token}: must land on {dst}"
                if LINK_HELD_DURING_TRANSIT:
                    key = frozenset((src, dst))
                    link_use[key] = link_use.get(key, 0) + 1
                position[drone] = dst
            elif rest in graph.zones:  # normal move
                src, dst = position[drone], rest
                zone = graph.zones[dst]
                assert zone.zone_type.cost == 1, f"{token}: needs 2 turns"
                assert not zone.is_blocked, token
                assert graph.find_connection(src, dst) is not None, token
                key = frozenset((src, dst))
                link_use[key] = link_use.get(key, 0) + 1
                position[drone] = dst
            else:  # departure toward a restricted zone
                src_name, _, dst = rest.partition("-")
                assert src_name == position[drone], token
                assert graph.zones[dst].zone_type.cost == 2, token
                assert graph.find_connection(src_name, dst) is not None
                flight[drone] = (src_name, dst)
                key = frozenset((src_name, dst))
                link_use[key] = link_use.get(key, 0) + 1
            if position[drone] == data.end.name and drone not in flight:
                delivered.add(drone)
        for key, used in link_use.items():
            a, b = sorted(key)
            conn = graph.find_connection(a, b)
            assert conn is not None
            assert used <= conn.max_link_capacity, f"link {a}-{b} turn {turn}"
        counts: dict[str, int] = {}
        for drone, zone_name in position.items():
            if drone in delivered or drone in flight:
                continue
            counts[zone_name] = counts.get(zone_name, 0) + 1
        for zone_name, count in counts.items():
            cap = graph.zones[zone_name].capacity
            assert cap is None or count <= cap, f"{zone_name} turn {turn}"
    assert len(delivered) == data.nb_drones, "not every drone delivered"
    assert not flight
    return len(lines)
