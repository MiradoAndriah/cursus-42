"""Randomised robustness test: random maps must always give valid output."""

import random
from pathlib import Path

from fly_in.app import FlyInApp
from fly_in.errors import FlyInError
from tests.helpers import check_output, write_map


def random_map(rng: random.Random) -> str:
    """Build a random (possibly unsolvable) map."""
    n = rng.randint(3, 9)
    lines = [f"nb_drones: {rng.randint(1, 12)}"]
    names = [f"z{i}" for i in range(n)]
    for i, name in enumerate(names):
        kind = "start_hub" if i == 0 else "end_hub" if i == n - 1 else "hub"
        meta = []
        if kind == "hub":
            kinds = ["normal", "normal", "priority", "restricted", "blocked"]
            meta.append(f"zone={rng.choice(kinds)}")
            meta.append(f"max_drones={rng.randint(1, 3)}")
        elif rng.random() < 0.3:
            meta.append("zone=restricted")
        lines.append(f"{kind}: {name} {i} {rng.randint(0, 5)} "
                     f"[{' '.join(meta)}]")
    pairs = set()
    for _ in range(rng.randint(n, 3 * n)):
        a, b = rng.sample(range(n), 2)
        pairs.add((min(a, b), max(a, b)))
    for a, b in sorted(pairs):
        lines.append(f"connection: {names[a]}-{names[b]} "
                     f"[max_link_capacity={rng.randint(1, 3)}]")
    return "\n".join(lines) + "\n"


def test_random_maps(tmp_path: Path) -> None:
    """200 random maps: valid output or a clean FlyInError."""
    rng = random.Random(1234)
    solved = 0
    for _ in range(200):
        path = write_map(tmp_path, random_map(rng))
        try:
            solution = FlyInApp(time_budget=0.05).solve(path)
        except FlyInError:
            continue
        check_output(solution.data, solution.result.lines)
        assert solution.result.total_turns >= solution.lower_bound
        solved += 1
    assert solved > 50
