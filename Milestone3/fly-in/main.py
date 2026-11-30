"""Entry point: python3 main.py <map_file> [options]."""

import argparse
import os
import sys

from fly_in.app import FlyInApp
from fly_in.errors import FlyInError
from fly_in.renderer import Renderer


def build_parser() -> argparse.ArgumentParser:
    """Create the command line parser."""
    parser = argparse.ArgumentParser(
        description="Route drones from the start hub to the end hub."
    )
    parser.add_argument("map_file", help="path to the map file")
    parser.add_argument("--visual", action="store_true",
                        help="print the zone state after every turn")
    parser.add_argument("--no-color", action="store_true",
                        help="disable ANSI colors")
    parser.add_argument("--time-budget", type=float, default=5.0,
                        help="seconds spent on extra optimisation runs")
    parser.add_argument("--seed", type=int, default=42,
                        help="seed of the random optimisation runs")
    return parser


def run(argv: list[str]) -> int:
    """Run the program and return the process exit code."""
    args = build_parser().parse_args(argv)
    try:
        solution = FlyInApp(args.time_budget, args.seed).solve(args.map_file)
    except FlyInError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    colors = (sys.stdout.isatty() and not args.no_color
              and "NO_COLOR" not in os.environ)
    renderer = Renderer(solution.data.graph, colors)
    result = solution.result
    if args.visual:
        print(renderer.render_map())
        print()
    for line, snap in zip(result.lines, result.snapshots):
        print(renderer.render_line(line))
        if args.visual:
            print(renderer.render_snapshot(snap, solution.data.nb_drones))
            print()
    print(
        renderer.render_summary(
            result, solution.data.nb_drones, solution.lower_bound
        ),
        file=sys.stderr,
    )
    return 0


def main() -> int:
    """Run safely: never leave with a raw traceback."""
    try:
        return run(sys.argv[1:])
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except BrokenPipeError:
        return 0
    except Exception as exc:  # last-resort safety net
        print(f"Unexpected error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
