"""Parser and validator for the map file format."""

import re
from dataclasses import dataclass

from fly_in.errors import ParseError
from fly_in.graph import Graph
from fly_in.models import Connection, Zone, ZoneType

_INT_RE = re.compile(r"[+-]?[0-9]+")
_POSITIVE_RE = re.compile(r"[0-9]+")
_ZONE_KEYS = frozenset({"zone", "color", "max_drones"})
_LINK_KEYS = frozenset({"max_link_capacity"})
_ZONE_PREFIXES = ("start_hub", "end_hub", "hub")


@dataclass
class MapData:
    """Result of a successful parsing."""

    nb_drones: int
    graph: Graph
    start: Zone
    end: Zone


class MapParser:
    """Reads a map file and builds a validated MapData."""

    def parse(self, path: str) -> MapData:
        """Parse a map file.

        Args:
            path: Path to the map file.

        Returns:
            The validated map description.

        Raises:
            ParseError: With line number and cause on any invalid input.
        """
        return self.parse_lines(self._read_lines(path))

    def parse_lines(self, lines: list[str]) -> MapData:
        """Parse the content of a map, given as a list of lines."""
        nb_drones: int | None = None
        graph = Graph()
        start: Zone | None = None
        end: Zone | None = None

        for line_no, raw in enumerate(lines, start=1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            prefix, sep, rest = line.partition(":")
            prefix, rest = prefix.strip(), rest.strip()
            if not sep:
                raise ParseError(
                    "expected '<keyword>: <value>' (missing ':')", line_no
                )
            if nb_drones is None:
                if prefix != "nb_drones":
                    raise ParseError(
                        "the first line must define 'nb_drones: <number>'",
                        line_no,
                    )
                nb_drones = self._parse_nb_drones(rest, line_no)
            elif prefix == "nb_drones":
                raise ParseError("'nb_drones' defined more than once",
                                 line_no)
            elif prefix in _ZONE_PREFIXES:
                zone = self._parse_zone(prefix, rest, line_no)
                if zone.is_start:
                    if start is not None:
                        raise ParseError("more than one start_hub", line_no)
                    start = zone
                if zone.is_end:
                    if end is not None:
                        raise ParseError("more than one end_hub", line_no)
                    end = zone
                try:
                    graph.add_zone(zone)
                except ValueError as exc:
                    raise ParseError(str(exc), line_no) from None
            elif prefix == "connection":
                self._parse_connection(rest, line_no, graph)
            else:
                raise ParseError(f"unknown keyword '{prefix}'", line_no)

        if nb_drones is None:
            raise ParseError("empty file: 'nb_drones' is missing")
        if start is None:
            raise ParseError("missing 'start_hub' definition")
        if end is None:
            raise ParseError("missing 'end_hub' definition")
        return MapData(nb_drones, graph, start, end)

    @staticmethod
    def _read_lines(path: str) -> list[str]:
        """Read a file safely and return its lines."""
        try:
            with open(path, "r", encoding="utf-8") as handle:
                return handle.read().splitlines()
        except FileNotFoundError:
            raise ParseError(f"file not found: '{path}'") from None
        except IsADirectoryError:
            raise ParseError(f"'{path}' is a directory") from None
        except PermissionError:
            raise ParseError(f"permission denied: '{path}'") from None
        except UnicodeDecodeError:
            raise ParseError(f"'{path}' is not a valid UTF-8 text file"
                             ) from None
        except OSError as exc:
            raise ParseError(f"cannot read '{path}': {exc}") from None

    def _parse_nb_drones(self, value: str, line_no: int) -> int:
        """Parse the value of 'nb_drones' (positive integer)."""
        return self._parse_positive(value, "nb_drones", line_no)

    def _parse_zone(self, prefix: str, rest: str, line_no: int) -> Zone:
        """Parse a start_hub / end_hub / hub line."""
        body, meta_raw = self._split_metadata(rest, line_no)
        parts = body.split()
        if len(parts) != 3:
            raise ParseError(
                f"expected '{prefix}: <name> <x> <y> [metadata]'", line_no
            )
        name, raw_x, raw_y = parts
        if "-" in name:
            raise ParseError(
                f"zone name '{name}' must not contain dashes", line_no
            )
        x = self._parse_int(raw_x, "x coordinate", line_no)
        y = self._parse_int(raw_y, "y coordinate", line_no)
        meta = self._parse_metadata(meta_raw, _ZONE_KEYS, line_no)

        zone_type = ZoneType.NORMAL
        if "zone" in meta:
            try:
                zone_type = ZoneType.from_string(meta["zone"])
            except ValueError:
                valid = ", ".join(z.value for z in ZoneType)
                raise ParseError(
                    f"invalid zone type '{meta['zone']}' "
                    f"(expected one of: {valid})",
                    line_no,
                ) from None
        max_drones = 1
        if "max_drones" in meta:
            max_drones = self._parse_positive(
                meta["max_drones"], "max_drones", line_no
            )
        is_start = prefix == "start_hub"
        is_end = prefix == "end_hub"
        if (is_start or is_end) and zone_type is ZoneType.BLOCKED:
            raise ParseError(
                f"the {prefix} cannot be a blocked zone", line_no
            )
        return Zone(name, x, y, zone_type, meta.get("color"), max_drones,
                    is_start, is_end)

    def _parse_connection(
        self, rest: str, line_no: int, graph: Graph
    ) -> None:
        """Parse a connection line and add it to the graph."""
        body, meta_raw = self._split_metadata(rest, line_no)
        if not body or any(ch.isspace() for ch in body):
            raise ParseError(
                "expected 'connection: <zone1>-<zone2> [metadata]'", line_no
            )
        names = body.split("-")
        if len(names) != 2 or not names[0] or not names[1]:
            raise ParseError(
                f"invalid connection '{body}': expected exactly "
                "'<zone1>-<zone2>' (zone names cannot contain dashes)",
                line_no,
            )
        zone_a, zone_b = names
        if zone_a == zone_b:
            raise ParseError(
                f"connection '{body}' links a zone to itself", line_no
            )
        for name in names:
            if not graph.has_zone(name):
                raise ParseError(
                    f"unknown zone '{name}' (connections must link "
                    "previously defined zones)",
                    line_no,
                )
        meta = self._parse_metadata(meta_raw, _LINK_KEYS, line_no)
        capacity = 1
        if "max_link_capacity" in meta:
            capacity = self._parse_positive(
                meta["max_link_capacity"], "max_link_capacity", line_no
            )
        try:
            graph.add_connection(Connection(zone_a, zone_b, capacity))
        except ValueError as exc:
            raise ParseError(str(exc), line_no) from None

    @staticmethod
    def _split_metadata(rest: str, line_no: int) -> tuple[str, str | None]:
        """Split 'body [metadata]' into (body, inner metadata or None)."""
        idx = rest.find("[")
        if idx == -1:
            if "]" in rest:
                raise ParseError("unexpected ']'", line_no)
            return rest.strip(), None
        tail = rest[idx:].strip()
        inner = tail[1:-1]
        if not tail.endswith("]") or "[" in inner or "]" in inner:
            raise ParseError(
                "malformed metadata: expected a single '[...]' block "
                "at the end of the line",
                line_no,
            )
        return rest[:idx].strip(), inner

    @staticmethod
    def _parse_metadata(
        inner: str | None, allowed: frozenset[str], line_no: int
    ) -> dict[str, str]:
        """Parse 'key=value key=value' into a dict (strict)."""
        result: dict[str, str] = {}
        if inner is None:
            return result
        for token in inner.split():
            key, sep, value = token.partition("=")
            if not sep or not key or not value:
                raise ParseError(
                    f"invalid metadata '{token}' (expected key=value)",
                    line_no,
                )
            if key not in allowed:
                raise ParseError(
                    f"unknown metadata key '{key}' (allowed: "
                    f"{', '.join(sorted(allowed))})",
                    line_no,
                )
            if key in result:
                raise ParseError(f"duplicate metadata key '{key}'", line_no)
            result[key] = value
        return result

    @staticmethod
    def _parse_int(raw: str, what: str, line_no: int) -> int:
        """Parse an integer (sign allowed)."""
        if not _INT_RE.fullmatch(raw):
            raise ParseError(f"{what} must be an integer, got '{raw}'",
                             line_no)
        return int(raw)

    @staticmethod
    def _parse_positive(raw: str, what: str, line_no: int) -> int:
        """Parse a strictly positive integer."""
        if not _POSITIVE_RE.fullmatch(raw) or int(raw) <= 0:
            raise ParseError(
                f"{what} must be a positive integer, got '{raw}'", line_no
            )
        return int(raw)
