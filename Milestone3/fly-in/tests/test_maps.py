"""End-to-end tests on every provided map."""

import glob
from pathlib import Path

import pytest

from fly_in.app import FlyInApp
from fly_in.errors import FlyInError
from tests.helpers import check_output, write_map

TARGETS = {
    "easy_linear": 6, "easy_fork": 8, "easy_capacity": 6,
    "medium_dead_end": 12, "medium_loop": 15, "medium_priority": 12,
    "hard_maze": 30, "hard_capacity": 35, "hard_ultimate": 45,
}


@pytest.mark.parametrize("path", sorted(glob.glob("maps/*.txt")))
def test_map_is_valid_and_within_target(path: str) -> None:
    """Output obeys all rules (independent checker) and meets targets."""
    solution = FlyInApp(time_budget=1.0).solve(path)
    turns = check_output(solution.data, solution.result.lines)
    assert turns == solution.result.total_turns
    assert turns >= solution.lower_bound
    name = Path(path).stem
    if name in TARGETS:
        assert turns <= TARGETS[name]


@pytest.mark.parametrize("path", sorted(glob.glob("maps/invalid/*.txt")))
def test_invalid_maps_fail_cleanly(path: str) -> None:
    """Invalid maps raise FlyInError (never a raw crash)."""
    with pytest.raises(FlyInError):
        FlyInApp(time_budget=0.1).solve(path)


def test_many_drones(tmp_path: Path) -> None:
    """The program handles any number of drones."""
    text = (
        "nb_drones: 200\nstart_hub: s 0 0\nhub: a 1 0 [max_drones=5]\n"
        "end_hub: e 2 0\nconnection: s-a [max_link_capacity=5]\n"
        "connection: a-e [max_link_capacity=5]\n"
    )
    solution = FlyInApp(time_budget=0.5).solve(write_map(tmp_path, text))
    assert check_output(solution.data, solution.result.lines) == 41


def test_single_drone_restricted_only(tmp_path: Path) -> None:
    """A restricted corridor takes 2 turns per step."""
    text = (
        "nb_drones: 1\nstart_hub: s 0 0\nhub: r 1 0 [zone=restricted]\n"
        "end_hub: e 2 0 [zone=restricted]\n"
        "connection: s-r\nconnection: r-e\n"
    )
    solution = FlyInApp(time_budget=0.1).solve(write_map(tmp_path, text))
    assert solution.result.lines == ["D1-s-r", "D1-r", "D1-r-e", "D1-e"]


def test_blocked_only_route(tmp_path: Path) -> None:
    """If the only route is blocked, a clear error is raised."""
    text = (
        "nb_drones: 1\nstart_hub: s 0 0\nhub: x 1 0 [zone=blocked]\n"
        "end_hub: e 2 0\nconnection: s-x\nconnection: x-e\n"
    )
    with pytest.raises(FlyInError, match="no path"):
        FlyInApp().solve(write_map(tmp_path, text))
