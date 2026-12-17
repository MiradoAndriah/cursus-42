"""Schedule the moves of the drones along the paths."""

from typing import Any

from get_data import Graph
Stock = dict[tuple[str, str], tuple[int, int]]
Moves = list[tuple[list[str], int]]


class Shedule:
    """Compute the turn by turn moves of the drones."""

    def get_meta(self, data: str) -> float:
        """Return the cost of a hub from its zone.

        Args:
            data: Metadata of the hub, for example "zone=restricted".

        Returns:
            2.0 for a restricted zone, 0.0 for a blocked zone and 1.0
            for the others.
        """
        tmp = data.split()
        after_trudata: list[str] = []
        for el in tmp:
            t = el.split("=")
            if t[0] == "zone":
                after_trudata.append(t[1])
        if after_trudata[0] == "restricted":
            return float(2)
        elif after_trudata[0] == "blocked":
            return float(0)
        else:
            return float(1)

    def get_weight(self, map: Graph) -> list[tuple[str, float]]:
        """Return the cost of the start hub, the end hub and the hubs.

        Args:
            map: Graph that contains the hubs.

        Returns:
            A list of (hub name, cost).

        Raises:
            Exception: If the start hub or the end hub is blocked.
        """
        lst: list[tuple[str, float]] = []
        hub = map.hub
        start = map.start_hub
        end = map.end_hub
        data_start = (start["name"],
                      self.get_meta(start["metadata"]))
        data_end = (end["name"],
                    self.get_meta(end["metadata"]))
        _, weight = data_start
        _, w = data_end
        if weight == 0.0:
            raise Exception("startHub blocked")
        elif w == 0.0:
            raise Exception("endHub blocked")
        else:
            lst.append(data_start)
            lst.append(data_end)
            for element in hub:
                hub_name = element["name"]
                zone = self.get_meta(element["metadata"])
                lst.append((hub_name, zone))
            return lst

    def stock_data(self, turn: list[list[tuple[str, str, str]]], info: Graph
                   ) -> list[list[Stock]]:
        """Count the drones on each hub and each link, turn by turn.

        Args:
            turn: For each turn, a list of (hub, link, drone).
            info: Graph of the map, used to read the capacity of the
                links and the name of the end hub.

        Returns:
            For each turn, a list of dicts {(hub, link): (drones on the
            hub, drones on the link)}.
        """
        gml = info.graph_max_link()
        end = info.end_hub.get("name", None)
        count_end = 0
        lst_turn: list[list[Stock]] = []
        for i, step in enumerate(turn):
            lst_tmp: list[Stock] = []
            seen: set[tuple[str, str]] = set()
            for content in step:
                dst, link, _ = content
                if (dst, link) in seen:
                    continue
                seen.add((dst, link))
                n = sum(1 for d, l, _ in step
                        if (d, l) == (dst, link))

                if i == len(turn) - 1:
                    count_end += n
                    val = count_end
                elif content in turn[i + 1]:
                    val = count_end if dst == end else 0
                elif dst == end:
                    count_end += n
                    val = count_end
                else:
                    nbr = sum(1 for d, l, _ in step
                              if (d, l) == (dst, link)
                              or link.split("-")[1] == l.split("-")[1])
                    val = nbr

                if n > gml[link]:
                    n -= gml[link]
                    d = {}
                    d[(dst, link)] = (val, n)
                else:
                    d = {}
                    d[(dst, link)] = (val, n)

                lst_tmp.append(d)
            lst_turn.append(lst_tmp)
        return lst_turn

    def show_turn(self, turn: list[list[tuple[str, str, str]]]) -> None:
        """Print the moves of each turn, one line per turn.

        A drone that is still on the same link at the next turn is shown
        with the name of the link, otherwise with its destination hub.
        In the last turn every drone is shown with its destination.

        Args:
            turn: For each turn, a list of (hub, link, drone).
        """
        for i, data in enumerate(turn):
            if i == len(turn) - 1:
                for e in data:
                    dst, l, drn = e
                    print(end=f"{drn}-{dst} ")
                print()
            else:
                for content in data:
                    dst, l, drn = content
                    if content in turn[i + 1]:
                        print(end=f"{drn}-{l} ")
                    else:
                        print(end=f"{drn}-{dst} ")
                print()

    def position_moves(self, drone: int, path: list[list[str]],
                       graph_hub: dict[str, int],
                       graph_link: dict[str, int],
                       end: str, graph: Graph
                       ) -> tuple[Moves, list[list[Stock]],
                                  list[list[tuple[str, str, str]]]]:
        """Move the drones along the paths, turn by turn.

        A drone waits if the next hub or the next link is full, and a
        restricted zone takes two turns to cross. The moves of each turn
        are printed.

        Args:
            drone: Number of drones.
            path: List of paths, a path is a list of hub names.
            graph_hub: Maximum number of drones on each hub.
            graph_link: Maximum number of drones on each link.
            end: Name of the end hub.
            graph: Graph of the map, used to read the cost of each hub.

        Returns:
            A tuple (moves, stock, view): the moves of each turn as
            ([moves], turn number), the result of stock_data, and the
            list of (hub, link, drone) of each turn.
        """
        position = {drn: 0 for drn in range(drone)}
        transit: dict[int, Any] = {drn: None for drn in range(drone)}
        position_move: Moves = []
        t: Any = 0

        dictionary_weigth = {k: w for k, w in self.get_weight(graph)}
        position_bool = {drn: False for drn in range(drone)}
        verified_maxdrone = {k: 0 for k in graph_hub}
        lst_view: list[list[tuple[str, str, str]]] = []
        while True:
            verified_maxlink: dict[str, int] = {}
            move: list[str] = []
            tp = -1
            t += 1

            lst_tmp: list[tuple[str, str, str]] = []
            for d in range(drone):
                if d > len(path) - 1:
                    tmp: Any = d - len(path)
                    if tmp > len(path) - 1:
                        tp = tp + 1 if tp < len(path) - 1 else 0
                        tmp = tp
                else:
                    tmp = d

                paths = path[tmp]
                pos = position[d]

                if pos == len(paths) - 1:
                    position_bool[d] = True
                    continue

                position_actual = paths[pos]

                if transit[d] is not None:
                    dest, actual, left = transit[d]
                    left -= 1
                    if left == 0:
                        position[d] += 1
                        verified_maxlink[f"{actual}-{dest}"] = (
                            verified_maxlink.get(
                                f"{actual}-{dest}", 0) + 1)
                        transit[d] = None
                        move.append(f"D{d + 1}-{dest}")
                    lst_tmp.append((dest, f"{actual}-{dest}", f"d{d + 1}"))
                    continue

                position_dest = paths[pos + 1]
                link = f"{position_actual}-{position_dest}"

                v_md = (verified_maxdrone.get(position_dest, 0) <
                        graph_hub.get(position_dest, 0))
                v_ml = verified_maxlink.get(link, 0) < graph_link.get(link, 1)
                if v_md and v_ml:
                    lst_tmp.append((position_dest, link, f"d{d + 1}"))
                    w = dictionary_weigth.get(position_dest, 1)

                    verified_maxdrone[position_dest] += 1
                    verified_maxlink[link] = verified_maxlink.get(link, 0) + 1
                    verified_maxdrone[position_actual] = max(
                        0, verified_maxdrone[position_actual] - 1)

                    if w == 2:
                        transit[d] = (position_dest, position_actual, w - 1)
                        move.append(f"D{d + 1}-{position_dest}")
                    else:
                        position[d] += 1
                        move.append(f"D{d + 1}-{position_dest}")
                else:
                    move.append(f"D{d + 1}-wait({position_actual})")

            if all(position_bool.values()):
                break
            position_move.append((move, t))
            verified_maxdrone[end] = 0
            lst_view.append(lst_tmp)

        temp = self.stock_data(lst_view, graph)
        return position_move, temp, lst_view
