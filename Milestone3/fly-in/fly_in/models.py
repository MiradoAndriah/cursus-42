"""Core data models: zones, connections, moves and drones."""

from dataclasses import dataclass, field
from enum import Enum

# A drone flying toward a restricted zone occupies the connection for the
# whole transit (departure turn AND arrival turn). Set to False to count
# only the departure turn.
LINK_HELD_DURING_TRANSIT = True


class ZoneType(Enum):
    """Kind of zone, which determines the movement cost."""

    NORMAL = "normal"
    BLOCKED = "blocked"
    RESTRICTED = "restricted"
    PRIORITY = "priority"

    @property
    def cost(self) -> int:
        """Return the number of turns needed to enter this zone."""
        if self is ZoneType.RESTRICTED:
            return 2
        return 1

    @classmethod
    def from_string(cls, raw: str) -> "ZoneType":
        """Convert a string to a ZoneType.

        Raises:
            ValueError: If the string is not a valid zone type.
        """
        for member in cls:
            if member.value == raw:
                return member
        raise ValueError(raw)


@dataclass
class Zone:
    """A node of the graph."""

    name: str
    x: int
    y: int
    zone_type: ZoneType = ZoneType.NORMAL
    color: str | None = None
    max_drones: int = 1
    is_start: bool = False
    is_end: bool = False

    @property
    def capacity(self) -> int | None:
        """Return the capacity, or None if unlimited (start and end)."""
        if self.is_start or self.is_end:
            return None
        return self.max_drones

    @property
    def is_blocked(self) -> bool:
        """Return True if drones can never enter this zone."""
        return self.zone_type is ZoneType.BLOCKED


@dataclass(frozen=True)
class Connection:
    """A bidirectional edge between two zones."""

    zone_a: str
    zone_b: str
    max_link_capacity: int = 1

    @property
    def key(self) -> frozenset[str]:
        """Return an order-independent identifier (a-b equals b-a)."""
        return frozenset((self.zone_a, self.zone_b))


@dataclass(frozen=True)
class Move:
    """One movement of a drone from a zone to an adjacent zone.

    Turns are 1-based. The drone is in ``src`` at the end of turn
    ``depart_turn - 1`` and in ``dst`` at the end of turn
    ``depart_turn + duration - 1``.
    """

    depart_turn: int
    src: str
    dst: str
    duration: int

    @property
    def arrival_turn(self) -> int:
        """Return the turn at the end of which the drone is in dst."""
        return self.depart_turn + self.duration - 1

    def link_turns(self) -> range:
        """Return the turns during which the connection is used."""
        if LINK_HELD_DURING_TRANSIT:
            return range(self.depart_turn, self.depart_turn + self.duration)
        return range(self.depart_turn, self.depart_turn + 1)


@dataclass
class Drone:
    """A drone following a pre-computed plan."""

    drone_id: int
    position: str
    plan: list[Move] = field(default_factory=list)
    in_flight: Move | None = None
    delivered: bool = False
    _cursor: int = field(default=0, repr=False)

    @property
    def label(self) -> str:
        """Return the output label, e.g. 'D1'."""
        return f"D{self.drone_id}"

    def peek_move(self) -> Move | None:
        """Return the next planned move without consuming it."""
        if self._cursor < len(self.plan):
            return self.plan[self._cursor]
        return None

    def pop_move(self) -> Move:
        """Consume and return the next planned move."""
        move = self.plan[self._cursor]
        self._cursor += 1
        return move
