*This project has been created as part of the 42 curriculum by `herinaan`.*

# Fly-in: Drone Routing Simulation


## Description

### Goal

Move a fleet of drones from a **start hub** to an **end hub** across a network of
hubs in as few turns as possible, while respecting the physical limits of the map:

- each hub can hold a limited number of drones at the same time (`max_drones`),
- each connection can carry a limited number of drones per turn (`max_link_capacity`),
- some zones are slower (`restricted`), preferred (`priority`) or forbidden (`blocked`).

The program reads a map file, validates it, computes the best routes, schedules the
drones turn by turn, prints the moves of each turn in the terminal, and replays the
whole simulation in a **pygame** window.

### Overview

| File                      | Role                                                                                                                                                                                                         |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `parsing.py`              | Reads the map file, removes comments and blank lines, checks the syntax of every line and the consistency of the whole map (duplicate hubs, unknown hubs in connections, duplicate or reversed connections). |
| `parsing_valid_format.py` | Validates hubs, connections and their `[metadata]` (brackets, keys, values, ranges).                                                                                                                         |
| `get_data.py`             | Turns the parsed file into `Hub` / `Connection` objects, fills in default metadata, builds the weighted graph (`Graph`) and finds the shortest routes (`Algo`).                                              |
| `sheduler.py`             | Simulates the drones turn by turn along the routes, enforcing hub and link capacities and restricted zones.                                                                                                  |
| `py_game.py`              | Entry point. Draws the map and animates the drones.                                                                                                                                                          |
| `Makefile`                | `install`, `run`, `debug`, `lint`, `clean` rules.                                                                                                                                                            |

Data flow:

```
map file  ─► simulation ─► parsing ─► GetData ─► Graph ─► Dijkstra ─► all shortest paths
                                                     │
                                                     ▼
                                   Shedule (turn by turn moves) ─► terminal output
                                                     │
                                                     ▼
                                             pygame animation
```

## Instructions

### Requirements

- Python 3.10 or newer (the code uses `list[...]` / `dict[...]` annotations)
- `pygame`
- `flake8` and `mypy` (only for `make lint`)
- An image named **`drone.png`** in the project root: it is loaded at start-up
  and scaled to 50×50 px to draw each drone.

### Installation and execution

```bash
make            # create .venv, install dependencies, run on the default map
make run        # same as above
make install    # only create the virtual environment and install dependencies
```

To run another map, either edit the `MAP` variable of the Makefile or call the
interpreter directly (from the project directory, because the image is loaded with a
relative path):

```bash
.venv/bin/python py_game.py maps/medium/02_circular_loop.txt
```

```bash
make run MAP=<map file>
```

The map path **must be the last command-line argument**.

### Other rules

```bash
make debug      # run under pdb
make lint       # flake8 + mypy (--disallow-untyped-defs --check-untyped-defs ...)
make clean      # remove *.pyc, __pycache__, .mypy_cache and .venv
```

### Controls in the window

| Key                 | Action                       |
| ------------------- | ---------------------------- |
| `Space`             | Pause / resume the animation |
| `q`                 | Quit                         |
| `r`                 | restart                         |
| Window close button | Quit                         |

### Map file format

```
# comments start with '#', empty lines are ignored
nb_drones: 4
start_hub: start 0 0 [color=green]
hub: roof1 1 0 [zone=priority color=blue max_drones=2]
hub: tunnel 1 2 [zone=restricted color=orange]
end_hub: goal 3 1 [color=yellow]
connection: start-roof1 [max_link_capacity=2]
connection: tunnel-goal
```

Rules enforced by the parser (each violation prints a message with the line number
and stops the program):

- One `key: value` per line, with exactly one `:` and exactly one space after it; no
  trailing space and no double space.
- `nb_drones` must be the **first** line, a positive integer, and appear once.
  `start_hub` and `end_hub` must appear exactly once.
- A hub is `name x y [metadata]`. The name cannot contain spaces or dashes, and `x`
  and `y` are integers. Hub names must be unique.
- Hub metadata is optional, enclosed in `[ ]`, at most 3 entries, no repeated key:

  | Key          | Values                                        | Default                                                                                            |
  | ------------ | --------------------------------------------- | -------------------------------------------------------------------------------------------------- |
  | `zone`       | `normal`, `restricted`, `priority`, `blocked` | `normal`                                                                                           |
  | `color`      | any pygame colour name                        | `green` (start), `red` (end), `orange` (hub with partial metadata), `white` (hub with no metadata) |
  | `max_drones` | positive integer                              | `1` (the end hub accepts all drones)                                                               |

- A connection is `name1-name2 [max_link_capacity=N]`, with `N` a positive integer
  (default `1`). Both hubs must exist. The same connection cannot be written twice,
  nor in both directions.
- The start and end hubs cannot be `blocked`, and there must be at least one path
  from start to end.

> **Direction:** connections are followed in the direction in which they are written
> (`a-b` lets drones go from `a` to `b`).

## Algorithm choices and implementation strategy

### 1. Parsing and validation

The file is processed as a pipeline of small, single-purpose steps
(`parse_file`): read with line numbers → drop blank lines → drop comments → split
each line on `:` → check spacing and special characters → group values by key
(`change_dict`) → validate keys, coordinates and metadata → check cross-references
between connections and hubs. Line numbers are carried along with every value, so
every error message can point at the exact line.

### 2. Graph construction

Each hub gets a **cost** from its zone: `restricted` = 2, `normal` / `priority` = 1,
`blocked` = 0. The cost of an edge `A → B` is `cost(A) + cost(B)`. A blocked hub has
no outgoing edge, so no route can cross it. Missing metadata is filled with the
defaults listed above, so the rest of the program can assume every hub is complete.

### 3. Route search: Dijkstra with *all* shortest predecessors

A single shortest path is not enough: if several drones all follow the same corridor
they queue up, while a second equally short corridor stays empty. The Dijkstra
implementation therefore keeps, for each hub, the **list of every predecessor that
gives the minimum cost**, and `Algo.path` walks these predecessors back from the end
hub to rebuild **all** shortest paths.

The paths are then reordered by `ordre_path`: at each fork, paths whose next hub is a
`priority` zone are placed first, so priority routes are used first when drones are
distributed.

Dijkstra is chosen because all costs are small non-negative numbers and the graphs
are small; the selection of the next hub is a linear scan, giving O(V²) overall,
which is perfectly adequate here (a binary heap would be the natural next step for
larger maps).

### 4. Drone distribution and turn-by-turn scheduling

Drones are assigned to the routes in order (drone 1 → route 1, drone 2 → route 2, …,
then cycling back to the first route). On every turn, each drone that has not yet
arrived tries to advance by one hop:

1. If the drone is **in transit** on a restricted connection, it finishes the
   crossing (restricted zones take two turns).
2. Otherwise it moves only if **both** conditions hold:
   - the destination hub still has room (`max_drones`), and
   - the link still has capacity this turn (`max_link_capacity`).
3. If not, it **waits** on its current hub and tries again next turn.

Drones are handled in a fixed order each turn, which makes the simulation fully
deterministic: the same map always gives the same output. The loop ends when all
drones have reached the end hub.

### 5. Output for the animation

During scheduling, the program also records, for every turn, the `(hub, link, drone)`
triples and the occupancy of each hub (`stock_data`). The animation uses this to
display the `n/max` counter under  end_hub at the end of every turn.

## Visual representation

The `pygame` window (1800 × 800) turns the text output into something you can follow
at a glance:

- **Automatic fit:** coordinates of the map are centred and scaled so the whole graph
  fills the window with an 80 px margin, whatever the size of the map.
- **Hubs** are circles coloured with their `color` metadata (start and end have
  distinct default colours), with the hub name written inside. An invalid colour
  falls back to red instead of crashing.
- **Occupancy counters** `n/max` in red under each hub show, turn after turn, how
  many drones are on the hub versus its capacity. A full hub immediately explains why
  a drone is waiting.
- **Connections** are drawn as thick green lines between hubs.
- **Drones** are drawn with a sprite (`drone.png`, 50×50) and move **smoothly**:
  positions are linearly interpolated between the hub at the start and the hub at the
  end of each turn, at 60 FPS. A move over a restricted zone is spread over two turns,
  so you can see it is slower. A drone that waits stays still.
- **Pause / quit** with `Space` and `q` to inspect a given moment of the simulation.

Together, this makes bottlenecks, queues, the benefit of using several routes and the
cost of restricted zones directly visible instead of having to read lists of moves.

## Example input and expected output

### Example 1 — linear path (`maps/easy/01_linear_path.txt`)

```
# Linear path: one corridor, two drones
nb_drones: 2
start_hub: start 0 0 [color=green]
hub: waypoint1 1 0 [color=blue]
hub: waypoint2 2 0 [color=blue]
end_hub: goal 3 0 [color=yellow]
connection: start-waypoint1
connection: waypoint1-waypoint2
connection: waypoint2-goal
```

Terminal output (one line per turn, `drone-destination`):

```
d1-waypoint1
d1-waypoint2 d2-waypoint1
d1-goal d2-waypoint2
d2-goal
```

The two drones share a single corridor, so the second leaves one turn later. Total:
**4 turns**. In the window you see two sprites travelling along the straight line,
the `1/1` counters appearing under `waypoint1` and `waypoint2` as they pass.

### Example 2 — fork with a restricted zone (`maps/medium/02_fork_restricted.txt`)

```
# Two routes: a fast priority one and a restricted one
nb_drones: 4
start_hub: start 0 0 [color=green]
hub: roof1 1 0 [zone=priority color=blue max_drones=2]
hub: roof2 2 0 [color=blue max_drones=2]
hub: tunnel 1 2 [zone=restricted color=orange]
end_hub: goal 3 1 [color=yellow]
connection: start-roof1 [max_link_capacity=2]
connection: roof1-roof2 [max_link_capacity=2]
connection: roof2-goal [max_link_capacity=2]
connection: start-tunnel
connection: tunnel-goal
```

Terminal output:

```
d1-roof1 d2-start-tunnel d3-roof1
d1-roof2 d2-tunnel d3-roof2
d1-goal d2-goal d3-goal d4-start-tunnel
d4-tunnel
d4-goal
```

Reading it: both routes have the same cost, so Dijkstra returns both, and the
`priority` route (via `roof1`) is listed first. Drones 1 and 3 fly over the roofs
(link capacity 2), drone 2 takes the tunnel. Entering the restricted zone takes two
turns, which is why it is shown as `d2-start-tunnel` (still on the connection) on the
first turn. Drone 4 waits on the first turn because the tunnel is already taken, then
follows. Total: **5 turns**.

### Example 3 — invalid map

```
nb_drones: 0
start_hub: start 0 0
end_hub: goal 3 0
connection: start-goal
```

The program prints an error that includes the line number and exits without opening
the window.

## Resources

### Classic references

- E. W. Dijkstra, *A note on two problems in connexion with graphs*, Numerische
  Mathematik 1, 1959, pp. 269–271 — the original shortest-path algorithm.
- T. Cormen, C. Leiserson, R. Rivest, C. Stein, *Introduction to Algorithms* —
  chapters on graph representation and single-source shortest paths.
- [Dijkstra's algorithm — Wikipedia](https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm)
- [Multi-agent pathfinding — Wikipedia](https://en.wikipedia.org/wiki/Multi-agent_pathfinding)
  (background on routing several agents under capacity constraints)
- [Python documentation](https://docs.python.org/3/)
- [Pygame documentation](https://www.pygame.org/docs/)
- [PEP 8 — Style Guide for Python Code](https://peps.python.org/pep-0008/)
- [PEP 257 — Docstring Conventions](https://peps.python.org/pep-0257/)
- [flake8](https://flake8.pycqa.org/) and [mypy](https://mypy.readthedocs.io/) documentation

### Use of AI

- **README.md**: The structure of this file was generated by an AI based on the project's source code.
- **Tool(s) used:** `<name of the assistant(s)>`
- **Tasks:** `<explaining the pathfinding approach, writing docstrings, drafting this README>`
- Special or complex cases (e.g., understanding Dijkstra's algorithm with multiple predecessors, interpolation in Pygame).
