"""Tests for the simulation engine (rule validation)."""

import pytest

from fly_in.errors import SimulationError
from fly_in.models import Drone, Move
from fly_in.parser import MapData, MapParser
from fly_in.simulation import Simulation

LINES = [
    "nb_drones: 2", "start_hub: s 0 0", "hub: a 1 0",
    "hub: r 2 0 [zone=restricted]", "end_hub: e 3 0",
    "connection: s-a", "connection: a-r", "connection: r-e",
    "connection: s-r",
]


def data() -> MapData:
    """Build the test map."""
    return MapParser().parse_lines(LINES)


def drones(plans: list[list[Move]]) -> list[Drone]:
    """Create drones from plans."""
    return [Drone(i + 1, "s", p) for i, p in enumerate(plans)]


def test_valid_restricted_flow() -> None:
    """A restricted move is announced on the connection first."""
    plan = [Move(1, "s", "a", 1), Move(2, "a", "r", 2), Move(4, "r", "e", 1)]
    result = Simulation(data().graph, drones([plan, [
        Move(1, "s", "r", 2), Move(3, "r", "e", 1)]])).run()
    assert result.lines[0] == "D1-a D2-s-r"
    assert result.lines[1] == "D1-a-r D2-r"
    assert result.lines[2] == "D1-r D2-e"
    assert result.lines[3] == "D1-e"
    assert result.total_turns == 4


def test_zone_over_capacity() -> None:
    """Two drones in a capacity-1 zone must be rejected."""
    plan = [Move(1, "s", "a", 1), Move(2, "a", "r", 2), Move(4, "r", "e", 1)]
    other = [Move(1, "s", "a", 1), Move(2, "a", "r", 2), Move(4, "r", "e", 1)]
    with pytest.raises(SimulationError, match="over capacity"):
        Simulation(data().graph, drones([plan, other])).run()


def test_wrong_duration() -> None:
    """Entering a restricted zone in 1 turn is illegal."""
    plan = [Move(1, "s", "r", 1), Move(2, "r", "e", 1)]
    with pytest.raises(SimulationError, match="duration"):
        Simulation(data().graph, drones([plan, plan[:0]])).run()


def test_missing_connection() -> None:
    """Moving between non adjacent zones is illegal."""
    plan = [Move(1, "s", "e", 1)]
    with pytest.raises(SimulationError, match="missing connection"):
        Simulation(data().graph, drones([plan, plan])).run()


def test_drone_that_never_arrives() -> None:
    """A drone without a full plan is reported."""
    ok = [Move(1, "s", "a", 1), Move(2, "a", "r", 2), Move(4, "r", "e", 1)]
    with pytest.raises(SimulationError, match="never reach"):
        Simulation(data().graph, drones([ok, [Move(2, "s", "a", 1)]])).run()
