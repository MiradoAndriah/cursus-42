"""Pygame display for Fly-in: quadcopters flying in a starry space.

Drones glide from hub to hub (like cars on a road) and a RETRY button
restarts the simulation from the beginning.

This file replaces the old py_game.py of the project: the class `Draw`
has the same interface (`Draw().loadings(shedule, graph)`), so the rest of
the project does not change. The drones are drawn with pygame shapes, no
image file is needed anymore.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional

import pygame
from get_data import Graph
from sheduler import Moves, Stock

WIDTH = 1400
HEIGHT = 850
MARGIN = 90
PANEL = 80
FPS = 60
STEP_MS = 1100
MOVE_MS = 900
NB_STARS = 160

SPACE_BLACK = (0, 0, 0)
LINK_COLOR = (70, 80, 120)
TEXT_COLOR = (230, 235, 255)
DEFAULT_ZONE = (90, 130, 200)
BLOCKED_COLOR = (45, 45, 55)
BUTTON_COLOR = (35, 40, 70)
BUTTON_HOVER = (70, 85, 150)
DRONE_COLORS = [
    (255, 200, 40), (80, 220, 255), (255, 110, 160),
    (130, 255, 130), (200, 150, 255), (255, 150, 60),
]

Point = tuple[int, int]
Color = tuple[int, int, int]
DroneState = tuple[str, str, Optional[str]]
Schedule = tuple[
    Moves, list[list[Stock]], list[list[tuple[str, str, str]]]]


def ease(p: float) -> float:
    """Smooth start and stop for a movement (p between 0 and 1)."""
    return p * p * (3 - 2 * p)


class Star:
    """A single twinkling star of the background."""

    def __init__(self, rng: random.Random) -> None:
        """Pick a random position, size and twinkle phase."""
        self.x = rng.randint(0, WIDTH)
        self.y = rng.randint(0, HEIGHT)
        self.size = rng.choice([1, 1, 1, 2])
        self.phase = rng.random() * 6.28
        self.speed = 0.001 + rng.random() * 0.003

    def draw(self, screen: pygame.Surface, ticks: int) -> None:
        """Draw the star with a brightness that changes over time."""
        level = 0.5 + 0.5 * math.sin(self.phase + ticks * self.speed)
        v = int(80 + 175 * level)
        pygame.draw.circle(screen, (v, v, v), (self.x, self.y), self.size)


class Button:
    """A clickable rectangle with a text."""

    def __init__(self, label: str, rect: pygame.Rect) -> None:
        """Store the label and the position of the button."""
        self.label = label
        self.rect = rect

    def draw(self, screen: pygame.Surface, font: pygame.font.Font) -> None:
        """Draw the button, lighter when the mouse is over it."""
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        color = BUTTON_HOVER if hover else BUTTON_COLOR
        pygame.draw.rect(screen, color, self.rect, border_radius=8)
        pygame.draw.rect(screen, TEXT_COLOR, self.rect, 1, border_radius=8)
        img = font.render(self.label, True, TEXT_COLOR)
        screen.blit(img, img.get_rect(center=self.rect.center))

    def clicked(self, event: pygame.event.Event) -> bool:
        """Return True if this mouse event is a click on the button."""
        return bool(
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )


class PygameRenderer:
    """Show the simulation turn by turn in a pygame window.

    Controls: SPACE = pause, LEFT/RIGHT = previous/next turn,
    R or RETRY button = restart, ESC = quit.
    """

    def __init__(self, history: list[Any], graph: Any = None) -> None:
        """Store the history (one snapshot per turn) and the graph."""
        self.history = history
        self.graph = graph
        self.statistics: dict[str, Any] = {}
        self.screen: Optional[pygame.Surface] = None
        self.font: Optional[pygame.font.Font] = None
        self.small_font: Optional[pygame.font.Font] = None
        self.positions: dict[str, Point] = {}
        self.radii: dict[str, int] = {}
        self.drone_size = 8
        self.stars: list[Star] = []
        self.frames: list[dict[int, DroneState]] = []
        self.anchor_cache: dict[int, dict[int, Point]] = {}
        self.label_cache: dict[int, set[int]] = {}
        self.pause_button = Button(
            "PAUSE", pygame.Rect(WIDTH - 260, HEIGHT - 50, 110, 36))
        self.retry_button = Button(
            "RETRY", pygame.Rect(WIDTH - 130, HEIGHT - 50, 110, 36))

    # ------------------------------------------------------------ setup
    def setup(self, graph: Any) -> None:
        """Open the window, create the stars and place the hubs."""
        self.graph = graph
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Fly-in")
        self.font = pygame.font.SysFont(None, 22)
        self.small_font = pygame.font.SysFont(None, 18)
        rng = random.Random(42)
        self.stars = [Star(rng) for _ in range(NB_STARS)]
        self.positions = self._compute_positions()
        self.radii = self._compute_radii()
        self.drone_size = self._compute_drone_size()

    def close(self) -> None:
        """Close the window."""
        pygame.quit()

    def _compute_positions(self) -> dict[str, Point]:
        """Scale the map coordinates to fit inside the window."""
        zones = self.graph.zones.values()
        xs = [z.x for z in zones]
        ys = [z.y for z in zones]
        span_x = max(max(xs) - min(xs), 1)
        span_y = max(max(ys) - min(ys), 1)
        usable_w = WIDTH - 2 * MARGIN
        usable_h = HEIGHT - 2 * MARGIN - PANEL
        result: dict[str, Point] = {}
        for name, zone in self.graph.zones.items():
            px = MARGIN + (zone.x - min(xs)) * usable_w // span_x
            py = MARGIN + (zone.y - min(ys)) * usable_h // span_y
            result[name] = (px, py)
        return result

    def _nearest(self, name: str) -> float:
        """Distance on screen from a hub to its closest other hub."""
        ax, ay = self.positions[name]
        best = float("inf")
        for other, (bx, by) in self.positions.items():
            if other != name:
                best = min(best, math.hypot(ax - bx, ay - by))
        return best

    def _capacity(self, name: str) -> int:
        """Return the number of drones a hub may hold.

        Start and end hubs can hold all drones.
        """
        zone = self.graph.zones[name]
        capacity: int = self.graph.nb_drones
        if not (zone.is_start or zone.is_end):
            capacity = int(zone.max_drones)
        return capacity

    def _compute_radii(self) -> dict[str, int]:
        """Size each hub for its drones, but never let hubs overlap."""
        radii: dict[str, int] = {}
        for name in self.graph.zones:
            cols = math.ceil(math.sqrt(min(self._capacity(name), 16)))
            wanted = max(22, min(cols * 14 + 14, 60))
            limit = max(14, int(self._nearest(name) * 0.45))
            radii[name] = min(wanted, limit)
        return radii

    def _step(self, name: str, count: int) -> int:
        """Space between two drones drawn inside a hub."""
        cols = max(1, math.ceil(math.sqrt(count)))
        return max(10, min(34, (2 * self.radii[name] - 24) // cols))

    def _compute_drone_size(self) -> int:
        """Pick a drone size that fits in the most crowded hub."""
        steps = [
            self._step(n, min(self._capacity(n), 16))
            for n in self.graph.zones
        ]
        return max(3, min(8, min(steps) // 2 - 1))

    def _build_frames(self) -> None:
        """Make one frame per turn, plus frame 0 (all drones at start)."""
        start = self.graph.start.name
        first: dict[int, DroneState] = {
            i: ("AT_ZONE", start, None)
            for i in range(1, self.graph.nb_drones + 1)
        }
        self.frames = [first]
        for snap in self.history:
            self.frames.append({
                d.id: (d.state, d.position, d.transit_to)
                for d in snap.drones
            })
        self.anchor_cache = {}
        self.label_cache = {}

    # --------------------------------------------------------- geometry
    def _grid_slots(self, name: str, count: int) -> list[Point]:
        """Return one position inside the hub for each drone."""
        cx, cy = self.positions[name]
        cols = max(1, math.ceil(math.sqrt(count)))
        rows = math.ceil(count / cols)
        step = self._step(name, count)
        slots: list[Point] = []
        for i in range(count):
            col = i % cols
            row = i // cols
            x = cx + int((col - (cols - 1) / 2) * step)
            y = cy + int((row - (rows - 1) / 2) * step) + 6
            slots.append((x, y))
        return slots

    def _anchors(self, index: int) -> dict[int, Point]:
        """Where each non-delivered drone sits in frame `index`."""
        if index in self.anchor_cache:
            return self.anchor_cache[index]
        by_zone: dict[str, list[int]] = {}
        anchors: dict[int, Point] = {}
        labelled: set[int] = set()
        for did, (state, pos, to) in sorted(self.frames[index].items()):
            if state in ("AT_ZONE", "DELIVERED"):
                by_zone.setdefault(pos, []).append(did)
            elif state == "IN_TRANSIT" and to is not None:
                ax, ay = self.positions[pos]
                bx, by = self.positions[to]
                anchors[did] = ((ax + bx) // 2, (ay + by) // 2)
                labelled.add(did)
        for name, ids in by_zone.items():
            roomy = self._step(name, len(ids)) >= 18
            for did, point in zip(ids, self._grid_slots(name, len(ids))):
                anchors[did] = point
                if roomy:
                    labelled.add(did)
        self.anchor_cache[index] = anchors
        self.label_cache[index] = labelled
        return anchors

    def _drone_points(self, index: int, p: float) -> dict[int, Point]:
        """Position of each drone while moving from frame index-1 to index."""
        prev_a = self._anchors(max(index - 1, 0))
        cur_a = self._anchors(index)
        t = ease(p)
        points: dict[int, Point] = {}
        for did, target in cur_a.items():
            origin = prev_a.get(did, target)
            points[did] = (
                int(origin[0] + (target[0] - origin[0]) * t),
                int(origin[1] + (target[1] - origin[1]) * t),
            )
        return points

    # ---------------------------------------------------------- drawing
    @staticmethod
    def _zone_color(zone: Any) -> Color:
        """Return the color of a zone (its color tag, or a default)."""
        if zone.zone_type.value == "blocked":
            return BLOCKED_COLOR
        if zone.color:
            try:
                c = pygame.Color(zone.color)
                return (c.r, c.g, c.b)
            except ValueError:
                pass
        return DEFAULT_ZONE

    @staticmethod
    def _drone_color(drone_id: int) -> Color:
        """Give each drone its own color."""
        return DRONE_COLORS[drone_id % len(DRONE_COLORS)]

    def _text(
        self, text: str, pos: Point, center: bool = True, small: bool = False
    ) -> None:
        """Draw a text at `pos`."""
        font = self.small_font if small else self.font
        assert self.screen is not None and font is not None
        img = font.render(text, True, TEXT_COLOR)
        rect = img.get_rect()
        if center:
            rect.center = pos
        else:
            rect.topleft = pos
        self.screen.blit(img, rect)

    def _draw_links(self) -> None:
        """Draw one line (a road) per connection."""
        assert self.screen is not None
        for name_a, name_b in self.graph.connections:
            pygame.draw.line(
                self.screen, LINK_COLOR,
                self.positions[name_a], self.positions[name_b], 2,
            )

    def _draw_zones(self, index: int, p: float) -> None:
        """Draw every hub like a small planet with its name."""
        assert self.screen is not None
        shown = index if p >= 1 or index == 0 else index - 1
        counts: dict[str, int] = {}
        delivered = 0
        for state, where, _ in self.frames[shown].values():
            if state == "AT_ZONE":
                counts[where] = counts.get(where, 0) + 1
            elif state == "DELIVERED":
                delivered += 1
        total = self.graph.nb_drones
        for name, zone in self.graph.zones.items():
            pos = self.positions[name]
            radius = self.radii[name]
            color = self._zone_color(zone)
            dark = (color[0] // 3, color[1] // 3, color[2] // 3)
            pygame.draw.circle(self.screen, dark, pos, radius)
            if zone.zone_type.value == "restricted":
                pygame.draw.circle(
                    self.screen, (255, 80, 80), pos, radius + 4, 3)
            pygame.draw.circle(self.screen, color, pos, radius, 3)
            self._text(name, (pos[0], pos[1] + radius + 14), small=True)
            top = (pos[0], pos[1] - radius - 14)
            if zone.is_end:
                self._text(f"{delivered}/{total}", top)
                continue
            n = counts.get(name, 0)
            if n and self._step(name, n) < 18:
                self._text(f"{n} drones", top, small=True)

    def _draw_drone(
        self, center: Point, color: Color, size: int, ticks: int
    ) -> None:
        """Draw one quadcopter: 4 arms, 4 spinning rotors, body, LED."""
        assert self.screen is not None
        cx, cy = center
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            rx = cx + sx * size
            ry = cy + sy * size
            pygame.draw.line(
                self.screen, (200, 200, 215), (cx, cy), (rx, ry), 3)
            pygame.draw.circle(
                self.screen, (60, 60, 75), (rx, ry), size // 2)
            angle = ticks * 0.04 * sx * sy
            for k in (0, 1):
                a = angle + k * math.pi / 2
                dx = int(math.cos(a) * size * 0.8)
                dy = int(math.sin(a) * size * 0.8)
                pygame.draw.line(
                    self.screen, (230, 230, 240),
                    (rx - dx, ry - dy), (rx + dx, ry + dy), 2)
        pygame.draw.circle(self.screen, color, center, size // 2 + 2)
        pygame.draw.circle(
            self.screen, (20, 20, 30), center, size // 2 + 2, 1)
        blink = (ticks // 250) % 2 == 0
        led = (255, 60, 60) if blink else (90, 20, 20)
        pygame.draw.circle(self.screen, led, (cx, cy), 2)

    def _draw_drones(self, index: int, p: float, ticks: int) -> None:
        """Draw every drone at its current (moving) position."""
        self._anchors(index)
        labelled = self.label_cache[index]
        for did, (x, y) in self._drone_points(index, p).items():
            bob = int(math.sin(ticks * 0.005 + did) * 2)
            size = self.drone_size
            self._draw_drone(
                (x, y + bob), self._drone_color(did), size, ticks)
            if did in labelled or did not in self.anchor_cache[index]:
                self._text(
                    f"D{did}", (x, y - size - 9 + bob), small=True)

    def _draw_panel(self, index: int, p: float, paused: bool) -> None:
        """Draw the status text and the buttons."""
        assert self.screen is not None and self.font is not None
        total = self.statistics.get("Drones", self.graph.nb_drones)
        shown = index if p >= 1 or index == 0 else index - 1
        delivered = self.history[shown - 1].delivered if shown > 0 else 0
        last = len(self.history)
        if index == last and p >= 1:
            state = "FINISHED"
        else:
            state = "PAUSED" if paused else "PLAYING"
        self._text(
            f"Turn {index}/{last}   Delivered {delivered}/{total}   "
            f"[{state}]", (20, HEIGHT - 45), center=False)
        self._text(
            "SPACE pause | LEFT/RIGHT step | R retry | ESC quit",
            (20, HEIGHT - 22), center=False)
        self.pause_button.label = "PLAY" if paused else "PAUSE"
        self.pause_button.draw(self.screen, self.font)
        self.retry_button.draw(self.screen, self.font)

    def _draw(self, index: int, p: float, paused: bool) -> None:
        """Draw the whole screen."""
        assert self.screen is not None
        ticks = pygame.time.get_ticks()
        self.screen.fill(SPACE_BLACK)
        for star in self.stars:
            star.draw(self.screen, ticks)
        self._draw_links()
        self._draw_zones(index, p)
        self._draw_drones(index, p, ticks)
        self._draw_panel(index, p, paused)
        pygame.display.flip()

    # ------------------------------------------------------------- loop
    def show(
        self,
        history: Optional[list[Any]] = None,
        statistics: Optional[dict[str, Any]] = None,
    ) -> None:
        """Run the window loop until the user quits."""
        if history is not None:
            self.history = history
        self.statistics = statistics or {}
        if not self.history:
            return
        self._build_frames()
        clock = pygame.time.Clock()
        last = len(self.history)
        index = 0
        paused = False
        anim_start = pygame.time.get_ticks()
        running = True

        while running:
            now = pygame.time.get_ticks()
            for event in pygame.event.get():
                restart = self.retry_button.clicked(event)
                if event.type == pygame.QUIT:
                    running = False
                elif self.pause_button.clicked(event):
                    paused = not paused
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_r:
                        restart = True
                    elif event.key == pygame.K_RIGHT and index < last:
                        index += 1
                        anim_start = now
                    elif event.key == pygame.K_LEFT and index > 0:
                        index -= 1
                        anim_start = now - MOVE_MS
                if restart:
                    index = 0
                    paused = False
                    anim_start = now

            if not paused and index < last and now - anim_start >= STEP_MS:
                index += 1
                anim_start = now

            p = min(1.0, (now - anim_start) / MOVE_MS)
            self._draw(index, p, paused)
            clock.tick(FPS)


# ------------------------------------------------------------------------
# Link with the project: the data of the project (Graph and schedule) is
# converted into what the renderer above needs.
# ------------------------------------------------------------------------
class ZoneType(Enum):
    """Kind of zone, the value is the word written in the map file."""

    NORMAL = "normal"
    BLOCKED = "blocked"
    RESTRICTED = "restricted"
    PRIORITY = "priority"


@dataclass
class Zone:
    """A hub of the map, ready to be drawn."""

    name: str
    x: int
    y: int
    zone_type: ZoneType
    color: Optional[str]
    max_drones: int
    is_start: bool
    is_end: bool


@dataclass
class DroneView:
    """Where one drone is at the end of a turn."""

    id: int
    state: str
    position: str
    transit_to: Optional[str]


@dataclass
class Snapshot:
    """All the drones at the end of one turn."""

    drones: list[DroneView]
    delivered: int


@dataclass
class MapView:
    """The map as the renderer wants it."""

    zones: dict[str, Zone]
    connections: list[tuple[str, str]]
    nb_drones: int
    start: Zone
    end: Zone


def read_meta(text: str) -> dict[str, str]:
    """Turn "color=red zone=normal [max_link_capacity=2]" into a dict."""
    meta: dict[str, str] = {}
    for word in text.replace("[", " ").replace("]", " ").split():
        key, sep, value = word.partition("=")
        if sep:
            meta[key] = value
    return meta


def make_zone(hub: dict[str, Any], is_start: bool, is_end: bool) -> Zone:
    """Convert one hub of the project (a dict) into a Zone."""
    meta = read_meta(str(hub["metadata"]))
    try:
        kind = ZoneType(meta.get("zone", "normal"))
    except ValueError:
        kind = ZoneType.NORMAL
    try:
        capacity = int(meta.get("max_drones", "1"))
    except ValueError:
        capacity = 1
    return Zone(
        name=str(hub["name"]), x=int(hub["x"]), y=int(hub["y"]),
        zone_type=kind, color=meta.get("color"), max_drones=capacity,
        is_start=is_start, is_end=is_end,
    )


def build_map(info: Graph) -> MapView:
    """Convert the Graph of the project into a MapView."""
    start = make_zone(info.start_hub, True, False)
    end = make_zone(info.end_hub, False, True)
    zones = {start.name: start, end.name: end}
    for hub in info.hub:
        zone = make_zone(hub, False, False)
        zones[zone.name] = zone
    links = [(c["name1"], c["name2"]) for c in info.connection]
    nb_drones = int(info.nb_drones["nb_drones"])
    return MapView(zones, links, nb_drones, start, end)


def build_history(schedule: Schedule, view: MapView) -> list[Snapshot]:
    """Turn the moves of the scheduler into one snapshot per turn.

    A move looks like "D1-hub" or "D3-wait(hub)". A drone that goes to a
    restricted zone has the same "D1-hub" twice: the first one is the
    start of the crossing, the second one is the arrival.
    """
    moves, _, _ = schedule
    end = view.end.name
    place = {i: view.start.name for i in range(1, view.nb_drones + 1)}
    crossing: dict[int, str] = {}
    history: list[Snapshot] = []
    for turn_moves, _ in moves:
        for entry in turn_moves:
            name, _, action = entry.partition("-")
            did = int(name[1:])
            if action.startswith("wait("):
                continue
            if did in crossing:
                place[did] = crossing.pop(did)
            elif view.zones[action].zone_type is ZoneType.RESTRICTED:
                crossing[did] = action
            else:
                place[did] = action
        drones: list[DroneView] = []
        delivered = 0
        for did, where in place.items():
            if did in crossing:
                drones.append(DroneView(
                    did, "IN_TRANSIT", where, crossing[did]))
            elif where == end:
                delivered += 1
                drones.append(DroneView(did, "DELIVERED", where, None))
            else:
                drones.append(DroneView(did, "AT_ZONE", where, None))
        history.append(Snapshot(drones, delivered))
    return history


class Draw:
    """Display the drones moving on the graph with pygame."""

    def loadings(self, shedule: Schedule, graph: Graph) -> None:
        """Open the window and play the simulation until it is closed.

        Args:
            shedule: Result of the scheduler, a tuple (moves, stock,
                view), only the moves are used.
            graph: Graph of the map.
        """
        view = build_map(graph)
        history = build_history(shedule, view)
        renderer = PygameRenderer(history, view)
        renderer.setup(view)
        try:
            renderer.show(history, {"Drones": view.nb_drones})
        finally:
            renderer.close()
