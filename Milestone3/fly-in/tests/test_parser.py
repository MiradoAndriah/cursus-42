"""Tests for the map parser."""

from pathlib import Path

import pytest

from fly_in.errors import ParseError
from fly_in.models import ZoneType
from fly_in.parser import MapParser
from tests.helpers import write_map

BASE = "nb_drones: 2\nstart_hub: a 0 0\nend_hub: b 1 0\n"


def parse(text: str) -> object:
    """Parse a map given as text."""
    return MapParser().parse_lines(text.splitlines())


def test_valid_map_file() -> None:
    """The provided example must parse."""
    data = MapParser().parse("maps/example.txt")
    assert data.nb_drones == 5
    assert data.graph.zones["roof1"].zone_type is ZoneType.RESTRICTED
    assert data.graph.zones["corridorA"].max_drones == 2
    conn = data.graph.find_connection("tunnelB", "corridorA")
    assert conn is not None and conn.max_link_capacity == 2


def test_comments_blank_lines_and_defaults() -> None:
    """Comments are ignored; defaults are applied."""
    data = MapParser().parse_lines(
        ["# c", "", "nb_drones: 3  # inline", "start_hub: a 0 0",
         "hub: m -1 2 [color=red]", "end_hub: b 1 0", "connection: a-m",
         "connection: m-b"]
    )
    zone = data.graph.zones["m"]
    assert (zone.x, zone.y, zone.max_drones) == (-1, 2, 1)
    assert zone.zone_type is ZoneType.NORMAL and zone.color == "red"


def test_metadata_any_order() -> None:
    """Tags can appear in any order."""
    data = MapParser().parse_lines(
        BASE.splitlines()
        + ["hub: m 2 2 [max_drones=3 color=blue zone=priority]"]
    )
    zone = data.graph.zones["m"]
    assert zone.max_drones == 3 and zone.zone_type is ZoneType.PRIORITY


def test_max_drones_ignored_on_start_and_end() -> None:
    """max_drones on start/end is accepted but ignored."""
    data = MapParser().parse_lines(
        ["nb_drones: 4", "start_hub: a 0 0 [max_drones=1]",
         "end_hub: b 1 0 [max_drones=2]", "connection: a-b"]
    )
    assert data.start.capacity is None and data.end.capacity is None


@pytest.mark.parametrize(
    "text, fragment",
    [
        ("", "empty"),
        ("start_hub: a 0 0\n", "first line"),
        ("nb_drones: 0\n", "positive"),
        ("nb_drones: -2\n", "positive"),
        ("nb_drones: abc\n", "positive"),
        ("nb_drones: 1.5\n", "positive"),
        ("nb_drones: 1\nnb_drones: 2\n", "more than once"),
        ("nb_drones: 1\nstart_hub: a 0 0\n", "end_hub"),
        ("nb_drones: 1\nend_hub: a 0 0\n", "start_hub"),
        (BASE + "start_hub: c 5 5\n", "more than one start"),
        (BASE + "end_hub: c 5 5\n", "more than one end"),
        (BASE + "hub: a 3 3\n", "duplicate zone"),
        (BASE + "hub: my-zone 3 3\n", "dash"),
        (BASE + "hub: c 3\n", "expected"),
        (BASE + "hub: c x 3\n", "integer"),
        (BASE + "hub: c 1.5 3\n", "integer"),
        (BASE + "hub: c 3 3 [zone=banana]\n", "invalid zone type"),
        (BASE + "hub: c 3 3 [max_drones=0]\n", "positive"),
        (BASE + "hub: c 3 3 [max_drones=-1]\n", "positive"),
        (BASE + "hub: c 3 3 [max_drones=x]\n", "positive"),
        (BASE + "hub: c 3 3 [color]\n", "key=value"),
        (BASE + "hub: c 3 3 [color=]\n", "key=value"),
        (BASE + "hub: c 3 3 [speed=2]\n", "unknown metadata"),
        (BASE + "hub: c 3 3 [color=red color=blue]\n", "duplicate"),
        (BASE + "hub: c 3 3 [color=red\n", "malformed"),
        (BASE + "hub: c 3 3 [color=red] junk\n", "malformed"),
        (BASE + "hub: c 3 3 color=red]\n", "unexpected"),
        (BASE + "connection: a-zz\n", "unknown zone"),
        (BASE + "connection: a-a\n", "itself"),
        (BASE + "connection: a-b\nconnection: b-a\n", "duplicate connection"),
        (BASE + "connection: a_b\n", "exactly"),
        (BASE + "connection: a-b-c\n", "exactly"),
        (BASE + "connection: a - b\n", "expected"),
        (BASE + "connection: a-b [max_link_capacity=0]\n", "positive"),
        (BASE + "connection: a-b [max_drones=2]\n", "unknown metadata"),
        (BASE + "connection a-b\n", "missing ':'"),
        (BASE + "teleport: a b\n", "unknown keyword"),
        ("nb_drones: 1\nstart_hub: a 0 0 [zone=blocked]\n"
         "end_hub: b 1 0\n", "blocked"),
        ("nb_drones: 1\nstart_hub: a 0 0\nend_hub: b 1 0\n"
         "connection: a-c\nhub: c 2 2\n", "unknown zone"),
    ],
)
def test_invalid_maps(text: str, fragment: str) -> None:
    """Every invalid input must raise a clear ParseError."""
    with pytest.raises(ParseError) as info:
        parse(text)
    assert fragment in str(info.value)


def test_error_contains_line_number() -> None:
    """Errors carry the offending line number."""
    with pytest.raises(ParseError) as info:
        parse("nb_drones: 1\nstart_hub: a 0 0\nhub: x y z\n")
    assert info.value.line_no == 3
    assert str(info.value).startswith("line 3:")


def test_file_errors(tmp_path: Path) -> None:
    """Missing file, directory and binary file raise ParseError."""
    with pytest.raises(ParseError):
        MapParser().parse(str(tmp_path / "missing.txt"))
    with pytest.raises(ParseError):
        MapParser().parse(str(tmp_path))
    binary = tmp_path / "bin.txt"
    binary.write_bytes(b"\xff\xfe\x00\x80")
    with pytest.raises(ParseError):
        MapParser().parse(str(binary))


def test_parse_from_file(tmp_path: Path) -> None:
    """parse() reads a real file."""
    path = write_map(tmp_path, BASE + "connection: a-b\n")
    assert MapParser().parse(path).nb_drones == 2
