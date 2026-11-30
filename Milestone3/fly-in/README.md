*This project has been created as part of the 42 curriculum by <login1>[, <login2>].*

# Fly-in

## Description

Fly-in routes a fleet of drones from a start hub to an end hub through a
network of zones, in the fewest possible simulation turns, while respecting
zone capacities (`max_drones`), connection capacities (`max_link_capacity`)
and zone types (`normal`, `priority`, `restricted` = 2 turns, `blocked`).

Pipeline: **parser -> static pathfinding -> space-time scheduler ->
simulation engine (rule validator) -> colored renderer**.

## Instructions

```
make install                                  # flake8, mypy, pytest
make run MAP=maps/easy_fork.txt               # default map
make run MAP=maps/hard_maze.txt ARGS="--visual"
make debug MAP=maps/easy_fork.txt             # python -m pdb
make lint                                     # flake8 + mypy (mandatory flags)
make lint-strict                              # flake8 + mypy --strict
make test                                     # pytest
make clean
```

Options of `main.py`: `--visual` (zone state after each turn),
`--no-color`, `--time-budget SECONDS` (default 5), `--seed N` (default 42).
Colors are enabled only on a terminal; piped output is plain text in the
required format. Metrics go to stderr.

## Project layout

| File | Role |
|---|---|
| `fly_in/models.py` | `ZoneType`, `Zone`, `Connection`, `Move`, `Drone` |
| `fly_in/graph.py` | `Graph` (adjacency list, no graph library) |
| `fly_in/parser.py` | `MapParser`: strict validation, errors with line number |
| `fly_in/pathfinding.py` | `PathFinder` (ABC), `DijkstraPathFinder` |
| `fly_in/reservation.py` | `ReservationTable` (zone/link usage per turn) |
| `fly_in/scheduler.py` | `SpaceTimePlanner`, `Scheduler` |
| `fly_in/simulation.py` | `Simulation`: replays plans and checks every rule |
| `fly_in/renderer.py` | `Renderer`: colored output, board, metrics |
| `fly_in/app.py` | `FlyInApp`: orchestration |

## Algorithm choices and implementation strategy

1. **Static Dijkstra** (`heapq`). Cost of a move = turn cost of the
   destination zone. Ties prefer paths with more priority zones. Used to
   detect unreachable ends and, run backwards from the end, to give each
   zone its minimal remaining time (a heuristic and a search horizon).
2. **Time-expanded graph.** A state is `(zone, turn)`. From a state a drone
   can *wait* (needs room in the zone next turn) or *move* to a neighbour
   (needs room on the link and, on arrival, in the zone). A restricted
   move jumps two turns ahead and holds the link for both turns.
3. **Sequential planning with reservations.** Drones are planned one after
   the other. Each gets its *earliest-arrival* plan given the reservations
   of the previous ones, which are then stored in the `ReservationTable`.
   This handles distribution over several paths, strategic waiting and
   capacity conflicts, and makes **deadlocks impossible** (everything is
   reserved ahead of time). Waiting at the start is free (unlimited), so
   among equal arrivals the planner prefers waiting there.
4. **Several cost models.** Only tie-breaking changes (waiting penalty,
   priority bonus, random zone noise). Models are tried until the proven
   lower bound is reached or the time budget is spent; the best schedule
   (turns, then sum of arrivals, then total cost) is kept. Seeded, so the
   output is reproducible.
5. **Lower bound.** `ceil(n / out_capacity) - 1 + shortest_path_cost`, where
   `out_capacity` is how many drones can leave the start per turn. It is
   shown in the summary to judge the quality of a result. It is not always
   tight.
6. **Independent validation.** `Simulation` re-checks adjacency, blocked
   zones, movement cost, zone and link capacity at every turn, and raises
   `SimulationError` on any violation.

**Complexity.** One drone: O(T * Z * deg) for T explored turns and Z zones.
All drones: O(N * T * Z * deg), T growing about linearly with N. Memory:
O(T * Z) states per search plus the reservation table. Paths are not
recomputed per turn: everything is planned once.

The result is a strong heuristic, **not a proof of optimality**.

**Rule interpretation (documented choices).**
- A drone flying toward a restricted zone holds the connection during the
  whole transit (departure turn and arrival turn). This is the strictest
  reading; switch with `LINK_HELD_DURING_TRANSIT` in `models.py`.
- A connection's capacity is shared by both directions.
- In-flight drones are written `D<ID>-<zoneA>-<zoneB>` (the connection).
- `max_drones` on start/end hubs is accepted and ignored.

## Visual representation

- Each movement is colored with the `color=` of its destination zone
  (ANSI; named colors like `orange`, `gold`, `purple` are supported; an
  unknown color falls back to plain text).
- `--visual` prints the zone legend first, then after each turn the state
  of the network: occupancy `used/capacity` per zone, the drone ids in it,
  drones in flight on a connection, and the number delivered.
- The summary shows the turn count, the proven lower bound, average turns
  per drone, average drones moved per turn and total path cost, which makes
  it easy to compare two solutions.

## Example

Input (`maps/example.txt`):

```
nb_drones: 5
start_hub: hub 0 0 [color=green]
end_hub: goal 10 10 [color=yellow]
hub: roof1 3 4 [zone=restricted color=red]
hub: roof2 6 2 [zone=normal color=blue]
hub: corridorA 4 3 [zone=priority color=green max_drones=2]
hub: tunnelB 7 4 [zone=normal color=red]
hub: obstacleX 5 5 [zone=blocked color=gray]
connection: hub-roof1
connection: hub-corridorA
connection: roof1-roof2
connection: roof2-goal
connection: corridorA-tunnelB [max_link_capacity=2]
connection: tunnelB-goal
```

Output (`make run MAP=maps/example.txt`), 6 turns:

```
D1-corridorA D3-hub-roof1
D1-tunnelB D2-corridorA D3-roof1
D1-goal D2-tunnelB D3-roof2 D4-corridorA
D2-goal D3-goal D4-tunnelB D5-corridorA
D4-goal D5-tunnelB
D5-goal
```

`D3-hub-roof1` is D3 in flight on the connection toward the restricted
zone; it lands in `roof1` on the next turn.

## Error handling

Invalid maps stop the program with a message such as
`Error: line 5: duplicate connection 'b-a'`. Covered: missing/duplicate
`nb_drones`, non-positive or non-integer values, duplicate zones or
connections, dashes in names, unknown zones, invalid zone types,
malformed or unknown metadata, several/missing start or end, blocked
start/end, unreadable files, and an end that cannot be reached.

## Testing

`make test`: parser (40+ invalid cases), pathfinding, simulation rules,
all provided maps checked by an **independent output checker**
(`tests/helpers.py`), 200 random maps, 200 drones.

## Resources

- Dijkstra's algorithm; time-expanded networks; Multi-Agent Path Finding
  (cooperative A*, prioritized planning); max-flow / min-cost flow
  (Ford-Fulkerson, Edmonds-Karp).
- Python docs: `dataclasses`, `enum`, `abc`, `heapq`, `argparse`; PEP 257;
  mypy and flake8 documentation.
- **AI usage:** TODO, describe honestly which tasks (e.g. scaffolding,
  test ideas, review) and which parts of the project.
